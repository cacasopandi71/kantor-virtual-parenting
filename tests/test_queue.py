import multiprocessing
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from pipeline.queue import QueueError, QueueStore, create_batch, validate_batch


def _crash_while_holding_lock(path, acquired):
    store = QueueStore(path)
    with store._lock():
        acquired.set()
        os._exit(0)


class ProductionQueueTests(unittest.TestCase):
    def test_batch_is_limited_to_three_and_initializes_jobs(self):
        batch = create_batch([{"topic": "Topik A"}, {"topic": "Topik B"}, {"topic": "Topik C"}])
        self.assertEqual(len(batch["jobs"]), 3)
        self.assertEqual({job["status"] for job in batch["jobs"]}, {"queued"})
        self.assertEqual(len({job["job_id"] for job in batch["jobs"]}), 3)
        self.assertEqual(batch["revision"], 0)

    def test_batch_rejects_invalid_inputs(self):
        for jobs in ([], [None], [{"topic": " "}], [{"topic": "A", "pillar": 7}],
                     [{"topic": "A", "age": ""}], [{"topic": "A", "job_id": ""}]):
            with self.subTest(jobs=jobs), self.assertRaises(QueueError):
                create_batch(jobs)
        with self.assertRaises(QueueError):
            create_batch([{"topic": "A"}, {"topic": "B"}], batch_id=" ")

    def test_batch_rejects_more_than_three_jobs_and_duplicate_id(self):
        with self.assertRaises(QueueError):
            create_batch([{"topic": str(i)} for i in range(4)])
        with self.assertRaises(QueueError):
            create_batch([{"topic": "A", "job_id": "same"},
                          {"topic": "B", "job_id": "same"}])

    def test_claim_is_sequential_and_complete_is_idempotent(self):
        with tempfile.TemporaryDirectory() as directory:
            store = QueueStore(Path(directory) / "queue.json")
            batch = store.create([{"topic": "A"}, {"topic": "B"}])
            first = store.claim_next()
            self.assertEqual(first["job_id"], batch["jobs"][0]["job_id"])
            self.assertIsNone(store.claim_next())
            result = {"manifest_id": "m1"}
            completed = store.complete(first["job_id"], result)
            self.assertEqual(completed["status"], "qc_passed")
            self.assertEqual(store.complete(first["job_id"], result)["result"], result)
            with self.assertRaises(QueueError):
                store.complete(first["job_id"], {"manifest_id": "different"})
            store.submit_for_ceo(first["job_id"])
            store.decide_ceo(first["job_id"], approved=True)
            # Retry pengiriman hasil yang sama setelah status bergerak tetap no-op.
            self.assertEqual(store.complete(first["job_id"], result)["status"], "approved")
            second = store.claim_next()
            self.assertEqual(second["job_id"], batch["jobs"][1]["job_id"])

    def test_ceo_transition_rules(self):
        with tempfile.TemporaryDirectory() as directory:
            store = QueueStore(Path(directory) / "queue.json")
            job_id = store.create([{"topic": "A"}])["jobs"][0]["job_id"]
            with self.assertRaises(QueueError):
                store.submit_for_ceo(job_id)
            store.claim_next()
            store.complete(job_id, {"qc": "pass"})
            waiting = store.submit_for_ceo(job_id)
            self.assertEqual(waiting["status"], "waiting_ceo")
            self.assertEqual(store.submit_for_ceo(job_id)["status"], "waiting_ceo")
            self.assertEqual(store.decide_ceo(job_id, approved=False)["status"], "rejected")
            with self.assertRaises(QueueError):
                store.decide_ceo(job_id, approved=True)

    def test_retry_then_terminal_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            store = QueueStore(Path(directory) / "queue.json")
            batch = store.create([{"topic": "A"}])
            job_id = batch["jobs"][0]["job_id"]
            for expected in ("retry_pending", "retry_pending", "failed"):
                store.claim_next()
                self.assertEqual(store.fail(job_id, "temporary")["status"], expected)
            self.assertIsNone(store.claim_next())

    def test_recovers_expired_processing_lease(self):
        with tempfile.TemporaryDirectory() as directory:
            store = QueueStore(Path(directory) / "queue.json")
            store.create([{"topic": "A"}])
            job_id = store.claim_next()["job_id"]
            batch = store.load()
            batch["jobs"][0]["attempt_started_at"] = (
                datetime.now(timezone.utc) - timedelta(hours=2)
            ).isoformat()
            store.save(batch)
            self.assertEqual(store.recover_stale(max_age_seconds=3600), [job_id])
            self.assertEqual(store.load()["jobs"][0]["status"], "retry_pending")

    def test_rejects_future_or_malformed_lease_timestamp(self):
        with tempfile.TemporaryDirectory() as directory:
            store = QueueStore(Path(directory) / "queue.json")
            store.create([{"topic": "A"}])
            store.claim_next()
            batch = store.load()
            batch["jobs"][0]["attempt_started_at"] = (
                datetime.now(timezone.utc) + timedelta(hours=1)
            ).isoformat()
            store.save(batch)
            with self.assertRaises(QueueError):
                store.recover_stale(max_age_seconds=60)

    def test_save_rejects_stale_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            store = QueueStore(Path(directory) / "queue.json")
            store.create([{"topic": "A"}])
            stale = store.load()
            store.claim_next()
            stale["jobs"][0]["topic"] = "stale overwrite"
            with self.assertRaisesRegex(QueueError, "snapshot antrean kedaluwarsa"):
                store.save(stale)
            self.assertEqual(store.load()["jobs"][0]["status"], "processing")

    def test_validation_rejects_inconsistent_persisted_data(self):
        batch = create_batch([{"topic": "A"}])
        broken = {**batch, "revision": -1}
        with self.assertRaises(QueueError):
            validate_batch(broken)
        broken = {**batch, "jobs": [{**batch["jobs"][0], "created_at": "not-a-date"}]}
        with self.assertRaises(QueueError):
            validate_batch(broken)
        broken = {**batch, "jobs": [{**batch["jobs"][0], "status": "processing"}]}
        with self.assertRaises(QueueError):
            validate_batch(broken)

    def test_os_lock_is_released_after_process_crash(self):
        if os.name == "nt":
            self.skipTest("uji crash lock menggunakan multiprocessing fork POSIX")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "queue.json"
            store = QueueStore(path, lock_timeout=2)
            store.create([{"topic": "A"}])
            acquired = multiprocessing.Event()
            process = multiprocessing.get_context("fork").Process(
                target=_crash_while_holding_lock, args=(path, acquired)
            )
            process.start()
            self.assertTrue(acquired.wait(2))
            process.join(2)
            self.assertEqual(process.exitcode, 0)
            self.assertEqual(store.claim_next()["status"], "processing")

    def test_queue_is_persisted_as_valid_json(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nested" / "queue.json"
            store = QueueStore(path)
            store.create([{"topic": "Persisten"}])
            loaded = store.load()
            self.assertEqual(loaded["jobs"][0]["topic"], "Persisten")
            self.assertGreaterEqual(loaded["revision"], 1)
            self.assertTrue(path.is_file())


if __name__ == "__main__":
    unittest.main()
