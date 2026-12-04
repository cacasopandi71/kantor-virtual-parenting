import tempfile
import time
import unittest
from pathlib import Path

from pipeline.artifacts import ArtifactRef
from pipeline.worker import LeaseLostError, WorkerConfig, run_once
from pipeline.worker_artifacts import build_qc_artifact_processor


class FakeRepository:
    def __init__(self, heartbeat_error=None):
        self.heartbeat_error = heartbeat_error
        self.completed = []
        self.failed = []

    def claim_next(self, batch_id, *, worker_id, lease_seconds):
        return {"job_id": "job-1", "fencing_token": 4}

    def heartbeat(self, batch_id, job_id, *, worker_id, fencing_token, lease_seconds):
        if self.heartbeat_error:
            raise self.heartbeat_error
        return {"fencing_token": fencing_token}

    def complete(self, batch_id, job_id, result, *, worker_id, fencing_token):
        self.completed.append(result)
        return {"job_id": job_id, "result": result}

    def fail(self, batch_id, job_id, error, *, worker_id, fencing_token):
        self.failed.append(error)
        return {"job_id": job_id, "error": error}


class FakeArtifactStore:
    def __init__(self, block=False):
        self.calls = []
        self.block = block
        self.ref = ArtifactRef(
            uri="s3://kvp-staging-artifacts/jobs/batch-1/job-1/video/abc",
            bucket="kvp-staging-artifacts",
            key="jobs/batch-1/job-1/video/abc",
            sha256="a" * 64,
            md5="b" * 32,
            size=12,
            content_type="video/mp4",
        )

    def put_file(self, path, *, batch_id, job_id, artifact_type, content_type):
        self.calls.append((Path(path), batch_id, job_id, artifact_type, content_type))
        if self.block:
            time.sleep(0.05)
        return self.ref


def worker_config():
    return WorkerConfig(
        worker_id="worker-1",
        lease_seconds=3,
        heartbeat_interval_seconds=0.01,
    )


class TestWorkerArtifacts(unittest.TestCase):
    def test_qc_passed_video_is_persisted_and_ref_is_committed(self):
        repository = FakeRepository()
        store = FakeArtifactStore()
        with tempfile.TemporaryDirectory() as tmp:
            video = Path(tmp) / "video.mp4"
            video.write_bytes(b"rendered-video")
            processor = build_qc_artifact_processor(
                store, "batch-1",
                lambda job, guard: {
                    "video_path": str(video),
                    "qc_passed": True,
                    "manifest": {"id": "job-1", "title": "Contoh"},
                },
            )
            completed = run_once(repository, "batch-1", worker_config(), processor)

        self.assertEqual(len(store.calls), 1)
        self.assertEqual(store.calls[0][1:], ("batch-1", "job-1", "video", "video/mp4"))
        result = completed["result"]
        self.assertTrue(result["qc_passed"])
        self.assertEqual(result["artifact_ref"], store.ref.to_dict())
        self.assertEqual(result["manifest"], {"id": "job-1", "title": "Contoh"})
        self.assertNotIn("video_path", result)
        self.assertEqual(len(repository.completed), 1)
        self.assertEqual(repository.failed, [])

    def test_qc_failure_never_uploads_artifact(self):
        repository = FakeRepository()
        store = FakeArtifactStore()
        with tempfile.TemporaryDirectory() as tmp:
            video = Path(tmp) / "video.mp4"
            video.write_bytes(b"bad-video")
            processor = build_qc_artifact_processor(
                store, "batch-1",
                lambda job, guard: {"video_path": str(video), "qc_passed": False},
            )
            with self.assertRaisesRegex(RuntimeError, "QC teknis lulus"):
                run_once(repository, "batch-1", worker_config(), processor)

        self.assertEqual(store.calls, [])
        self.assertEqual(repository.completed, [])
        self.assertEqual(len(repository.failed), 1)

    def test_lost_lease_during_upload_prevents_queue_completion(self):
        repository = FakeRepository(heartbeat_error=RuntimeError("lease unavailable"))
        store = FakeArtifactStore(block=True)
        with tempfile.TemporaryDirectory() as tmp:
            video = Path(tmp) / "video.mp4"
            video.write_bytes(b"rendered-video")
            processor = build_qc_artifact_processor(
                store, "batch-1",
                lambda job, guard: {"video_path": str(video), "qc_passed": True,\n                                   "manifest": {"id": "job-1"}},
            )
            with self.assertRaises(LeaseLostError):
                run_once(repository, "batch-1", worker_config(), processor)

        self.assertEqual(len(store.calls), 1)
        self.assertEqual(repository.completed, [])
        self.assertEqual(repository.failed, [])

    def test_manifest_identity_is_validated_before_upload(self):
        repository = FakeRepository()
        store = FakeArtifactStore()
        with tempfile.TemporaryDirectory() as tmp:
            video = Path(tmp) / "video.mp4"
            video.write_bytes(b"rendered-video")
            processor = build_qc_artifact_processor(
                store, "batch-1",
                lambda job, guard: {
                    "video_path": str(video), "qc_passed": True,
                    "manifest": {"id": "different-job"},
                },
            )
            with self.assertRaisesRegex(RuntimeError, "id yang sama dengan job"):
                run_once(repository, "batch-1", worker_config(), processor)
        self.assertEqual(store.calls, [])
        self.assertEqual(repository.completed, [])
        self.assertEqual(len(repository.failed), 1)

    def test_batch_and_content_type_are_validated_before_processing(self):
        store = FakeArtifactStore()
        with self.assertRaises(ValueError):
            build_qc_artifact_processor(store, "", lambda job, guard: {})
        with self.assertRaises(ValueError):
            build_qc_artifact_processor(store, "batch-1", lambda job, guard: {}, content_type="video")


if __name__ == "__main__":
    unittest.main(verbosity=2)
