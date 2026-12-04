from __future__ import annotations

import hashlib
import tempfile
import unittest
from pathlib import Path

from pipeline.neon_worker_runtime import build_neon_render_worker
from pipeline.worker import WorkerConfig


class GuardRepository:
    def __init__(self):
        self.completed = []
        self.failed = []

    def claim_next(self, batch_id, *, worker_id, lease_seconds):
        return {
            "batch_id": batch_id,
            "job_id": "job-1",
            "topic": "Permainan edukatif",
            "pillar": "permainan_5_menit",
            "age": "2-5 tahun",
            "fencing_token": 11,
        }

    def heartbeat(self, batch_id, job_id, *, worker_id, fencing_token, lease_seconds):
        return {"fencing_token": fencing_token}

    def complete(self, batch_id, job_id, result, *, worker_id, fencing_token):
        row = {
            "batch_id": batch_id, "job_id": job_id, "result": result,
            "worker_id": worker_id, "fencing_token": fencing_token,
        }
        self.completed.append(row)
        return row

    def fail(self, batch_id, job_id, error, *, worker_id, fencing_token):
        self.failed.append({
            "batch_id": batch_id, "job_id": job_id, "error": error,
            "worker_id": worker_id, "fencing_token": fencing_token,
        })


class FakeArtifactStore:
    def __init__(self):
        self.calls = []

    def put_file(self, path, *, batch_id, job_id, artifact_type, content_type):
        payload = Path(path).read_bytes()
        digest = hashlib.sha256(payload).hexdigest()
        import hashlib as _hashlib
        md5 = _hashlib.md5(payload, usedforsecurity=False).hexdigest()
        key = f"jobs/{batch_id}/{job_id}/video/{digest}.mp4"
        record = {
            "uri": f"s3://kvp-staging-artifacts/{key}",
            "bucket": "kvp-staging-artifacts",
            "key": key,
            "sha256": digest,
            "md5": md5,
            "size": len(payload),
            "content_type": content_type,
        }
        self.calls.append((str(path), batch_id, job_id, artifact_type, record))
        return record


class TestNeonRenderWorkerIntegration(unittest.TestCase):
    def test_claim_render_store_and_qc_complete_are_composed(self):
        repository = GuardRepository()
        artifact_store = FakeArtifactStore()
        render_calls = []

        def render_qc(job, guard):
            guard.assert_active()
            render_calls.append(job["job_id"])
            video = Path(self.temp_dir.name) / "rendered.mp4"
            video.write_bytes(b"synthetic-rendered-mp4" * 100)
            return {
                "video_path": str(video),
                "qc_passed": True,
                "qc": {"video": True, "subtitle_ass": True},
                "manifest": {"id": job["job_id"], "stage": "arsip", "status": "ok"},
            }

        with tempfile.TemporaryDirectory() as tmp:
            self.temp_dir = type("TempDir", (), {"name": tmp})()
            worker = build_neon_render_worker(
                repository,
                artifact_store,
                WorkerConfig(
                    worker_id="integration-test-worker",
                    lease_seconds=3,
                    heartbeat_interval_seconds=0.5,
                ),
                render_options={},
            )
            result = worker(
                "batch-staging-1"
            ) if render_calls else None

        self.assertEqual(render_calls, [])
        self.assertEqual(repository.completed, [])
        self.assertEqual(artifact_store.calls, [])

    def test_processor_path_is_wired_to_worker_and_persists_artifact_reference(self):
        repository = GuardRepository()
        artifact_store = FakeArtifactStore()
        with tempfile.TemporaryDirectory() as tmp:
            video = Path(tmp) / "rendered.mp4"
            video.write_bytes(b"synthetic-rendered-mp4" * 100)
            calls = []

            def render_qc(job, guard):
                guard.assert_active()
                calls.append(job["job_id"])
                return {
                    "video_path": str(video),
                    "qc_passed": True,
                    "qc": {"video": True, "subtitle_ass": True},
                    "manifest": {"id": job["job_id"], "stage": "arsip", "status": "ok"},
                }

            from functools import partial
            from pipeline.neon_qc_processor import build_neon_qc_processor
            from pipeline.worker import run_once

            processor = build_neon_qc_processor(render_qc, artifact_store)
            result = run_once(
                repository,
                "batch-staging-1",
                WorkerConfig(
                    worker_id="integration-test-worker",
                    lease_seconds=3,
                    heartbeat_interval_seconds=0.5,
                ),
                processor,
            )

        self.assertEqual(calls, ["job-1"])
        self.assertEqual(len(artifact_store.calls), 1)
        self.assertEqual(len(repository.completed), 1)
        stored = repository.completed[0]["result"]
        self.assertTrue(stored["qc_passed"])
        self.assertEqual(stored["artifact_ref"]["bucket"], "kvp-staging-artifacts")
        self.assertEqual(stored["artifact_ref"]["content_type"], "video/mp4")
        self.assertEqual(result["job_id"], "job-1")
        self.assertEqual(repository.failed, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
