from __future__ import annotations

import unittest
from unittest.mock import patch

from pipeline.neon_worker_runtime import build_neon_render_worker
from pipeline.worker import WorkerConfig


class FakeRepository:
    def __init__(self):
        self.claims = []
    def claim_next(self, batch_id, *, worker_id, lease_seconds):
        self.claims.append(batch_id)
        return None
    def heartbeat(self, *args, **kwargs):
        raise AssertionError("heartbeat must not run without a claim")
    def complete(self, *args, **kwargs):
        raise AssertionError("complete must not run without a claim")
    def fail(self, *args, **kwargs):
        raise AssertionError("fail must not run without a claim")


class FakeArtifactStore:
    def put_file(self, *args, **kwargs):
        raise AssertionError("artifact store must not run without a claim")


class TestNeonWorkerRuntime(unittest.TestCase):
    def test_composes_queue_worker_and_drive_free_processor_lazily(self):
        repository = FakeRepository()
        worker = build_neon_render_worker(
            repository, FakeArtifactStore(),
            WorkerConfig("worker-test", lease_seconds=9, heartbeat_interval_seconds=1),
            render_options={"font": "DejaVu Sans"},
        )
        self.assertIsNone(worker("batch-1"))
        self.assertEqual(repository.claims, ["batch-1"])

    def test_rejects_empty_batch_id_before_claim(self):
        repository = FakeRepository()
        worker = build_neon_render_worker(
            repository, FakeArtifactStore(),
            WorkerConfig("worker-test", lease_seconds=9, heartbeat_interval_seconds=1),
        )
        with self.assertRaises(ValueError):
            worker(" ")
        self.assertEqual(repository.claims, [])


if __name__ == "__main__":
    unittest.main()
