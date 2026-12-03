import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from pipeline.queue import QueueError, QueueStore, create_batch, validate_batch


class ProductionQueueTests(unittest.TestCase):
    def test_batch_is_limited_to_three_and_initializes_jobs(self):
        batch = create_batch([
            {"topic": "Topik A"},
            {"topic": "Topik B"},
            {"topic": "Topik C"},
        ])
        self.assertEqual(len(batch["jobs"]), 3)
        self.assertEqual({job["status"] for job in batch["jobs"]}, {"queued"})
        self.assertEqual(len({job["job_id"] for job in batch["jobs"]}), 3)

    def test_batch_rejects_more_than_three_jobs(self):
        with self.assertRaises(QueueError):
            create_batch([{"topic": str(i)} for i in range(4)])

    def test_batch_rejects_empty_topic_and_duplicate_id(self):
        with self.assertRaises(QueueError):
            create_batch([{"topic": "  "}])
        with self.assertRaises(QueueError):
            create_batch([
                {"topic": "A", "job_id": "same"},
                {"topic": "B", "job_id": "same"},
            ])

    def test_claim_is_sequential_and_complete_is_idempotent(self):
        with tempfile.TemporaryDirectory() as directory:
            store = QueueStore(Path(directory) / "queue.json")
            batch = store.create([{"topic": "A"}, {"topic": "B"}])
            first = store.claim_next()
            self.assertEqual(first["job_id"], batch["jobs"][0]["job_id"])
            self.assertIsNone(store.claim_next())
            completed = store.complete(first["job_id"], {"manifest_id": "m1"})
            self.assertEqual(completed["status"], "qc_passed")
            self.assertEqual(store.complete(first["job_id"], {"ignored": True})["result"],
                             {"manifest_id": "m1"})
            second = store.claim_next()
            self.assertEqual(second["job_id"], batch["jobs"][1]["job_id"])

    def test_retry_then_terminal_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            store = QueueStore(Path(directory) / "queue.json")
            batch = store.create([{"topic": "A"}])
            job_id = batch["jobs"][0]["job_id"]
            store.claim_next()
            self.assertEqual(store.fail(job_id, "temporary")["status"], "retry_pending")
            store.claim_next()
            self.assertEqual(store.fail(job_id, "temporary again")["status"], "retry_pending")
            store.claim_next()
            failed = store.fail(job_id, "permanent")
            self.assertEqual(failed["status"], "failed")
            self.assertIsNone(store.claim_next())

    def test_rejects_invalid_state_and_prevents_invalid_transitions(self):
        with tempfile.TemporaryDirectory() as directory:
            store = QueueStore(Path(directory) / "queue.json")
            batch = store.create([{"topic": "A"}])
            with self.assertRaises(QueueError):
                store.complete(batch["jobs"][0]["job_id"], {})
            broken = dict(batch)
            broken["jobs"] = [dict(batch["jobs"][0], status="unknown")]
            with self.assertRaises(QueueError):
                validate_batch(broken)

    def test_recovers_expired_processing_lease(self):
        with tempfile.TemporaryDirectory() as directory:
            store = QueueStore(Path(directory) / "queue.json")
            store.create([{"topic": "A"}])
            job = store.claim_next()
            job_id = job["job_id"]
            batch = store.load()
            old = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
            batch["jobs"][0]["attempt_started_at"] = old
            store.save(batch)
            self.assertEqual(store.recover_stale(max_age_seconds=3600), [job_id])
            self.assertEqual(store.load()["jobs"][0]["status"], "retry_pending")

    def test_queue_is_persisted_as_valid_json(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nested" / "queue.json"
            store = QueueStore(path)
            store.create([{"topic": "Persisten"}])
            loaded = store.load()
            self.assertEqual(loaded["jobs"][0]["topic"], "Persisten")
            self.assertTrue(path.is_file())


if __name__ == "__main__":
    unittest.main()
