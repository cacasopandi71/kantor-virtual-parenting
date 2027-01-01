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

    def test_one_claim_runs_qc_processor_and_commits_artifact_contract(self):
        import tempfile
        from pathlib import Path

        class ClaimedRepository(FakeRepository):
            def __init__(self):
                super().__init__()
                self.completed = []
            def claim_next(self, batch_id, *, worker_id, lease_seconds):
                self.claims.append(batch_id)
                return {"batch_id": batch_id, "job_id": "job-1", "fencing_token": 4}
            def complete(self, batch_id, job_id, result, *, worker_id, fencing_token):
                self.completed.append(result)
                return {"job_id": job_id, "status": "qc_passed", "result": result}
            def fail(self, *args, **kwargs):
                raise AssertionError("unexpected worker failure")

        class ArtifactStore:
            def put_file(self, path, *, batch_id, job_id, artifact_type, content_type):
                key = f"jobs/{batch_id}/{job_id}/video/" + "a" * 64
                return {
                    "uri": "s3://staging/" + key, "bucket": "staging", "key": key,
                    "sha256": "a" * 64, "md5": "b" * 32,
                    "size": Path(path).stat().st_size, "content_type": "video/mp4",
                }

        with tempfile.TemporaryDirectory() as directory:
            video = Path(directory) / "result.mp4"
            video.write_bytes(b"synthetic-mp4")
            repository = ClaimedRepository()
            with patch("pipeline.neon_worker_runtime.render_qc_job") as render:
                render.return_value = {
                    "video_path": video, "qc_passed": True,
                    "manifest": {"id": "job-1", "stage": "arsip"},
                    "qc": {"technical_passed": True},
                }
                worker = build_neon_render_worker(
                    repository, ArtifactStore(),
                    WorkerConfig("worker-test", lease_seconds=9, heartbeat_interval_seconds=1),
                )
                result = worker("batch-1")

            self.assertEqual(result["status"], "qc_passed")
            self.assertEqual(len(repository.completed), 1)
            committed = repository.completed[0]
            self.assertTrue(committed["qc_passed"])
            self.assertEqual(committed["manifest"]["id"], "job-1")
            self.assertTrue(committed["artifact_ref"]["key"].startswith("jobs/batch-1/job-1/video/"))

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
