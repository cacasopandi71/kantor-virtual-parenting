from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from pipeline.neon_qc_processor import (
    NeonQCProcessorError,
    build_neon_qc_processor,
)


class Guard:
    def __init__(self):
        self.assertions = 0
        self.active = True

    def assert_active(self):
        self.assertions += 1
        if not self.active:
            raise RuntimeError("lease lost")


class FakeArtifactStore:
    def __init__(self):
        self.calls = []

    def put_file(self, path, **kwargs):
        self.calls.append((Path(path), kwargs))
        return {
            "uri": "s3://staging/jobs/batch-1/job-1/video/abc",
            "bucket": "staging",
            "key": "jobs/batch-1/job-1/video/abc",
            "sha256": "a" * 64,
            "md5": "b" * 32,
            "size": Path(path).stat().st_size,
            "content_type": "video/mp4",
        }


class TestNeonQCProcessor(unittest.TestCase):
    def test_stores_qc_video_and_returns_outbox_contract_without_drive(self):
        with tempfile.TemporaryDirectory() as directory:
            video = Path(directory) / "result.mp4"
            video.write_bytes(b"synthetic-mp4")
            guard = Guard()
            store = FakeArtifactStore()
            calls = []

            def render_qc(job, received_guard):
                calls.append(job["job_id"])
                self.assertIs(received_guard, guard)
                return {
                    "video_path": video,
                    "qc_passed": True,
                    "manifest": {"id": "job-1", "stage": "arsip", "status": "ok"},
                    "qc": {"subtitle_ass": True, "technical_passed": True},
                }

            result = build_neon_qc_processor(render_qc, store)(
                {"batch_id": "batch-1", "job_id": "job-1", "topic": "uji"},
                guard,
            )

            self.assertEqual(calls, ["job-1"])
            self.assertEqual(len(store.calls), 1)
            self.assertGreaterEqual(guard.assertions, 4)
            self.assertTrue(result["qc_passed"])
            self.assertEqual(result["artifact_type"], "video")
            self.assertEqual(result["manifest"]["id"], "job-1")
            self.assertEqual(result["artifact_ref"]["bucket"], "staging")
            self.assertNotIn("video_path", result)

    def test_rejects_invalid_dependencies_at_construction(self):
        with self.assertRaises(TypeError):
            build_neon_qc_processor(None, FakeArtifactStore())
        with self.assertRaises(TypeError):
            build_neon_qc_processor(lambda job, guard: {}, object())

    def test_rejects_qc_failure_before_storage(self):
        with tempfile.TemporaryDirectory() as directory:
            video = Path(directory) / "result.mp4"
            video.write_bytes(b"synthetic-mp4")
            store = FakeArtifactStore()
            processor = build_neon_qc_processor(
                lambda job, guard: {
                    "video_path": video, "qc_passed": False,
                    "manifest": {"id": "job-1"}, "qc": {},
                },
                store,
            )
            with self.assertRaises(NeonQCProcessorError):
                processor({"batch_id": "batch-1", "job_id": "job-1"}, Guard())
            self.assertEqual(store.calls, [])

    def test_rejects_manifest_for_different_job_before_storage(self):
        with tempfile.TemporaryDirectory() as directory:
            video = Path(directory) / "result.mp4"
            video.write_bytes(b"synthetic-mp4")
            store = FakeArtifactStore()
            processor = build_neon_qc_processor(
                lambda job, guard: {
                    "video_path": video, "qc_passed": True,
                    "manifest": {"id": "other-job"}, "qc": {},
                },
                store,
            )
            with self.assertRaises(NeonQCProcessorError):
                processor({"batch_id": "batch-1", "job_id": "job-1"}, Guard())
            self.assertEqual(store.calls, [])

    def test_lease_loss_after_render_prevents_storage(self):
        with tempfile.TemporaryDirectory() as directory:
            video = Path(directory) / "result.mp4"
            video.write_bytes(b"synthetic-mp4")
            store = FakeArtifactStore()
            guard = Guard()

            def render(job, received_guard):
                received_guard.active = False
                return {
                    "video_path": video, "qc_passed": True,
                    "manifest": {"id": "job-1"}, "qc": {},
                }

            processor = build_neon_qc_processor(render, store)
            with self.assertRaises(RuntimeError):
                processor({"batch_id": "batch-1", "job_id": "job-1"}, guard)
            self.assertEqual(store.calls, [])


if __name__ == "__main__":
    unittest.main()
