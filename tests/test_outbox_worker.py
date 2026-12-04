import time
import unittest

from pipeline.outbox_worker import (
    OutboxLeaseLostError,
    OutboxWorkerConfig,
    run_outbox_once,
)


class FakeOutboxRepository:
    def __init__(self, heartbeat_error=None, event=True):
        self.heartbeat_error = heartbeat_error
        self.event = {
            "outbox_id": 7, "fencing_token": 3, "status": "processing",
            "event_type": "drive_review_handoff",
            "payload": {"manifest": {"id": "job-1"}},
        } if event else None
        self.completed = []
        self.failed = []
        self.heartbeats = 0

    def claim_outbox_next(self, *, worker_id, lease_seconds, event_types=None):
        return self.event

    def heartbeat_outbox(self, outbox_id, *, worker_id, fencing_token, lease_seconds):
        self.heartbeats += 1
        if self.heartbeat_error:
            raise self.heartbeat_error
        return {"fencing_token": fencing_token}

    def complete_drive_handoff(self, outbox_id, *, worker_id, fencing_token, drive_receipt):
        self.completed.append((outbox_id, worker_id, fencing_token, drive_receipt))
        return {"outbox_id": outbox_id, "status": "delivered"}

    def fail_outbox(self, outbox_id, *, worker_id, fencing_token, error, retry_after_seconds=60):
        self.failed.append((outbox_id, worker_id, fencing_token, error, retry_after_seconds))
        return {"outbox_id": outbox_id, "status": "failed"}


def config():
    return OutboxWorkerConfig(
        worker_id="drive-worker", lease_seconds=3,
        heartbeat_interval_seconds=0.01, retry_after_seconds=5,
    )


class TestOutboxWorker(unittest.TestCase):
    def test_claim_process_and_complete_drive_handoff(self):
        repo = FakeOutboxRepository()
        seen = []

        def process(event, guard):
            guard.assert_active()
            seen.append(event["payload"]["manifest"]["id"])
            return {"manifest_id": "mock-manifest", "video_file_id": "mock-video"}

        result = run_outbox_once(repo, config(), process, event_types=["drive_review_handoff"])
        self.assertEqual(result["status"], "delivered")
        self.assertEqual(seen, ["job-1"])
        self.assertEqual(len(repo.completed), 1)
        self.assertEqual(repo.failed, [])

    def test_no_event_returns_none_without_processing(self):
        repo = FakeOutboxRepository(event=False)
        called = []
        result = run_outbox_once(repo, config(), lambda event, guard: called.append(True))
        self.assertIsNone(result)
        self.assertEqual(called, [])
        self.assertEqual(repo.completed, [])

    def test_processor_error_is_retried_only_while_lease_is_active(self):
        repo = FakeOutboxRepository()
        with self.assertRaisesRegex(RuntimeError, "Drive unavailable"):
            run_outbox_once(
                repo, config(),
                lambda event, guard: (_ for _ in ()).throw(RuntimeError("Drive unavailable")),
            )
        self.assertEqual(len(repo.failed), 1)
        self.assertEqual(repo.failed[0][-1], 5)
        self.assertEqual(repo.completed, [])

    def test_lost_lease_prevents_complete_and_fail(self):
        repo = FakeOutboxRepository(heartbeat_error=RuntimeError("lease unavailable"))

        def slow_process(event, guard):
            time.sleep(0.05)
            guard.assert_active()
            return {"manifest_id": "never-committed"}

        with self.assertRaises(OutboxLeaseLostError):
            run_outbox_once(repo, config(), slow_process)
        self.assertEqual(repo.completed, [])
        self.assertEqual(repo.failed, [])


    def test_receipt_commit_failure_retries_without_duplicate_external_side_effect(self):
        class CommitFlakyRepository(FakeOutboxRepository):
            def __init__(self):
                super().__init__()
                self.commit_attempts = 0

            def complete_drive_handoff(self, outbox_id, *, worker_id, fencing_token, drive_receipt):
                self.commit_attempts += 1
                if self.commit_attempts == 1:
                    # Drive has already accepted the upload, but the DB commit
                    # response is lost. The event will be reclaimed after lease expiry.
                    raise ConnectionError("database commit acknowledgement lost")
                return super().complete_drive_handoff(
                    outbox_id, worker_id=worker_id,
                    fencing_token=fencing_token, drive_receipt=drive_receipt,
                )

        repo = CommitFlakyRepository()
        external_objects = {}
        processor_calls = []

        def idempotent_processor(event, guard):
            guard.assert_active()
            processor_calls.append(event["outbox_id"])
            # Model Drive Bridge's stable idempotency key: the same event
            # retry resolves to the same external file rather than creating
            # a second object.
            key = ("WAITING", "job-1.mp4", "sha256:video")
            external_objects.setdefault(key, "drive-file-1")
            return {"video_file_id": external_objects[key]}

        with self.assertRaisesRegex(ConnectionError, "acknowledgement lost"):
            run_outbox_once(repo, config(), idempotent_processor)

        result = run_outbox_once(repo, config(), idempotent_processor)

        self.assertEqual(result["status"], "delivered")
        self.assertEqual(repo.commit_attempts, 2)
        self.assertEqual(processor_calls, [7, 7])
        self.assertEqual(len(external_objects), 1)
        self.assertEqual(len(repo.completed), 1)
        self.assertEqual(repo.failed, [])

    def test_invalid_config_is_rejected(self):
        with self.assertRaises(ValueError):
            OutboxWorkerConfig(worker_id="", lease_seconds=3, heartbeat_interval_seconds=0.1)
        with self.assertRaises(ValueError):
            OutboxWorkerConfig(worker_id="worker", lease_seconds=3, heartbeat_interval_seconds=1)
        with self.assertRaises(ValueError):
            OutboxWorkerConfig(worker_id="worker", retry_after_seconds=86401)


if __name__ == "__main__":
    unittest.main(verbosity=2)
