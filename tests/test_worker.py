import threading
import time
import unittest

from pipeline.worker import LeaseLostError, WorkerConfig, run_once


class FakeRepository:
    _UNSET = object()

    def __init__(self, job=_UNSET, heartbeat_error=None, heartbeat_token=None):
        self.job = ({
            "job_id": "job-1",
            "worker_id": "worker-1",
            "fencing_token": 7,
        } if job is self._UNSET else job)
        self.heartbeat_error = heartbeat_error
        self.heartbeat_token = heartbeat_token
        self.heartbeats = 0
        self.completed = []
        self.failed = []
        self.claims = []

    def claim_next(self, batch_id, *, worker_id, lease_seconds):
        self.claims.append((batch_id, worker_id, lease_seconds))
        if self.job is None:
            return None
        return dict(self.job)

    def heartbeat(self, batch_id, job_id, *, worker_id, fencing_token, lease_seconds):
        if self.heartbeat_error:
            raise self.heartbeat_error
        self.heartbeats += 1
        return {"fencing_token": self.heartbeat_token if self.heartbeat_token is not None else fencing_token}

    def complete(self, batch_id, job_id, result, *, worker_id, fencing_token):
        record = {"job_id": job_id, "result": result, "worker_id": worker_id, "fencing_token": fencing_token}
        self.completed.append(record)
        return record

    def fail(self, batch_id, job_id, error, *, worker_id, fencing_token):
        record = {"job_id": job_id, "error": error, "worker_id": worker_id, "fencing_token": fencing_token}
        self.failed.append(record)
        return record


def config(**kwargs):
    values = {
        "worker_id": "worker-1",
        "lease_seconds": 3,
        "heartbeat_interval_seconds": 0.01,
    }
    values.update(kwargs)
    return WorkerConfig(**values)


class TestQueueWorker(unittest.TestCase):
    def test_claim_process_heartbeat_and_complete(self):
        repository = FakeRepository()

        def process(job, guard):
            deadline = time.monotonic() + 1
            while repository.heartbeats == 0 and time.monotonic() < deadline:
                time.sleep(0.005)
            guard.assert_active()
            return {"asset_uri": "mock://video", "qc_passed": True}

        result = run_once(repository, "batch-1", config(), process)
        self.assertEqual(result["job_id"], "job-1")
        self.assertEqual(result["result"]["qc_passed"], True)
        self.assertGreaterEqual(repository.heartbeats, 1)
        self.assertEqual(len(repository.completed), 1)
        self.assertEqual(repository.failed, [])
        self.assertEqual(repository.completed[0]["fencing_token"], 7)

    def test_no_claim_returns_none_without_processing(self):
        repository = FakeRepository(job=None)
        called = []
        result = run_once(repository, "batch-1", config(), lambda job, guard: called.append(job))
        self.assertIsNone(result)
        self.assertEqual(called, [])
        self.assertEqual(repository.completed, [])

    def test_heartbeat_failure_prevents_complete_and_fail(self):
        repository = FakeRepository(heartbeat_error=RuntimeError("db heartbeat unavailable"))

        def process(job, guard):
            time.sleep(0.04)
            guard.assert_active()
            return {"asset_uri": "mock://must-not-commit"}

        with self.assertRaises(LeaseLostError):
            run_once(repository, "batch-1", config(), process)
        self.assertEqual(repository.completed, [])
        self.assertEqual(repository.failed, [])

    def test_changed_fencing_token_prevents_complete(self):
        repository = FakeRepository(heartbeat_token=99)

        def process(job, guard):
            time.sleep(0.04)
            guard.assert_active()
            return {"asset_uri": "mock://stale"}

        with self.assertRaises(LeaseLostError):
            run_once(repository, "batch-1", config(), process)
        self.assertEqual(repository.completed, [])
        self.assertEqual(repository.failed, [])

    def test_processor_error_is_recorded_as_fail_then_propagated(self):
        repository = FakeRepository()

        def process(job, guard):
            guard.assert_active()
            raise ValueError("render failed")

        with self.assertRaisesRegex(ValueError, "render failed"):
            run_once(repository, "batch-1", config(), process)
        self.assertEqual(repository.completed, [])
        self.assertEqual(len(repository.failed), 1)
        self.assertIn("ValueError: render failed", repository.failed[0]["error"])
        self.assertEqual(repository.failed[0]["fencing_token"], 7)

    def test_invalid_heartbeat_interval_rejected_before_claim(self):
        repository = FakeRepository()
        with self.assertRaises(ValueError):
            config(heartbeat_interval_seconds=1.0)
        self.assertEqual(repository.claims, [])

    def test_processor_must_return_dict(self):
        repository = FakeRepository()
        with self.assertRaisesRegex(TypeError, "dict"):
            run_once(repository, "batch-1", config(), lambda job, guard: "not-a-dict")
        self.assertEqual(len(repository.failed), 1)
        self.assertEqual(repository.completed, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
