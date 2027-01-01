from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from pipeline.job_checkpoint import JobCheckpoint, JobCheckpointError, file_identity


class Guard:
    def __init__(self):
        self.active = True
        self.calls = 0
    def assert_active(self):
        self.calls += 1
        if not self.active:
            raise RuntimeError("lease lost")


class TestJobCheckpoint(unittest.TestCase):
    def test_atomic_checkpoint_reloads_only_matching_job_and_fingerprint(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output = root / "clip.mp4"
            output.write_bytes(b"verified-clip")
            guard = Guard()
            checkpoint = JobCheckpoint(
                root / ".checkpoint.json", job_id="job-1",
                fingerprint="a" * 64, guard=guard,
            )
            checkpoint.update_scene(0, clip_file=file_identity(output))
            restored = JobCheckpoint(
                root / ".checkpoint.json", job_id="job-1",
                fingerprint="a" * 64, guard=guard,
            )
            self.assertEqual(restored.scene(0)["clip_file"]["sha256"],
                             file_identity(output)["sha256"])
            self.assertEqual(JobCheckpoint.valid_file(restored.scene(0)["clip_file"]), output)

    def test_rejects_checkpoint_reuse_for_different_job_or_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "checkpoint.json"
            guard = Guard()
            JobCheckpoint(path, job_id="job-1", fingerprint="a" * 64,
                          guard=guard).save()
            with self.assertRaises(JobCheckpointError):
                JobCheckpoint(path, job_id="job-2", fingerprint="a" * 64,
                              guard=guard)
            with self.assertRaises(JobCheckpointError):
                JobCheckpoint(path, job_id="job-1", fingerprint="b" * 64,
                              guard=guard)

    def test_corrupted_or_modified_cached_file_is_never_reused(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "audio.mp3"
            path.write_bytes(b"original")
            record = file_identity(path)
            path.write_bytes(b"tampered")
            self.assertIsNone(JobCheckpoint.valid_file(record))

    def test_checkpoint_write_is_fenced(self):
        with tempfile.TemporaryDirectory() as tmp:
            guard = Guard()
            checkpoint = JobCheckpoint(
                Path(tmp) / "checkpoint.json", job_id="job-1",
                fingerprint="a" * 64, guard=guard,
            )
            guard.active = False
            with self.assertRaises(RuntimeError):
                checkpoint.save()
            self.assertFalse(checkpoint.path.exists())


if __name__ == "__main__":
    unittest.main()
