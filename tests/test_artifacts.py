import io
import tempfile
import unittest
from pathlib import Path

from pipeline.artifacts import (
    ArtifactConflictError,
    ArtifactStoreError,
    NeonArtifactStore,
)


class FakeS3:
    def __init__(self):
        self.objects = {}
        self.put_calls = 0

    def head_object(self, *, Bucket, Key):
        try:
            item = self.objects[(Bucket, Key)]
        except KeyError as exc:
            error = Exception("not found")
            error.response = {
                "Error": {"Code": "404"},
                "ResponseMetadata": {"HTTPStatusCode": 404},
            }
            raise error from exc
        return {
            "ContentLength": len(item["body"]),
            "ContentType": item["content_type"],
            "Metadata": dict(item["metadata"]),
        }

    def put_object(self, *, Bucket, Key, Body, ContentLength, ContentType, Metadata):
        body = Body.read()
        if len(body) != ContentLength:
            raise AssertionError("unexpected content length")
        self.put_calls += 1
        self.objects[(Bucket, Key)] = {
            "body": body,
            "content_type": ContentType,
            "metadata": dict(Metadata),
        }

    def get_object(self, *, Bucket, Key):
        item = self.objects[(Bucket, Key)]
        return {"Body": io.BytesIO(item["body"])}


class TestNeonArtifactStore(unittest.TestCase):
    def setUp(self):
        self.client = FakeS3()
        self.store = NeonArtifactStore("kvp-staging-artifacts", self.client)

    def test_put_is_content_addressed_and_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "video.mp4"
            source.write_bytes(b"mock-video-binary")
            first = self.store.put_file(
                source, batch_id="batch-1", job_id="job-1",
                artifact_type="video", content_type="video/mp4",
            )
            second = self.store.put_file(
                source, batch_id="batch-1", job_id="job-1",
                artifact_type="video", content_type="video/mp4",
            )
        self.assertEqual(first, second)
        self.assertTrue(first.uri.startswith("s3://kvp-staging-artifacts/jobs/"))
        self.assertEqual(self.client.put_calls, 1)
        self.assertEqual(first.size, len(b"mock-video-binary"))

    def test_get_file_verifies_sha_md5_and_size(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "video.mp4"
            target = Path(tmp) / "restored" / "video.mp4"
            source.write_bytes(b"mock-video-binary")
            ref = self.store.put_file(
                source, batch_id="batch-1", job_id="job-1",
                artifact_type="video", content_type="video/mp4",
            )
            restored = self.store.get_file(ref.to_dict(), target)
            self.assertEqual(restored.read_bytes(), source.read_bytes())

    def test_get_file_rejects_tampered_object(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "video.mp4"
            target = Path(tmp) / "restored.mp4"
            source.write_bytes(b"original")
            ref = self.store.put_file(
                source, batch_id="batch-1", job_id="job-1",
                artifact_type="video", content_type="video/mp4",
            )
            item = self.client.objects[(ref.bucket, ref.key)]
            item["body"] = b"tampered"
            with self.assertRaises(ArtifactConflictError):
                self.store.get_file(ref, target)
            self.assertFalse(target.exists())

    def test_put_rejects_conflicting_existing_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "video.mp4"
            source.write_bytes(b"original")
            ref = self.store.put_file(
                source, batch_id="batch-1", job_id="job-1",
                artifact_type="video", content_type="video/mp4",
            )
            self.client.objects[(ref.bucket, ref.key)]["metadata"]["sha256"] = "0" * 64
            with self.assertRaises(ArtifactConflictError):
                self.store.put_file(
                    source, batch_id="batch-1", job_id="job-1",
                    artifact_type="video", content_type="video/mp4",
                )
            self.assertEqual(self.client.put_calls, 1)

    def test_get_file_rejects_reference_from_another_branch_bucket(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ArtifactStoreError, "bucket branch"):
                self.store.get_file({
                    "uri": "s3://production-bucket/jobs/a/b/video/abc",
                    "bucket": "production-bucket",
                    "key": "jobs/a/b/video/abc",
                    "sha256": "a" * 64,
                    "md5": "b" * 32,
                    "size": 1,
                    "content_type": "video/mp4",
                }, Path(tmp) / "video.mp4")

    def test_invalid_identity_segment_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "video.mp4"
            source.write_bytes(b"video")
            with self.assertRaisesRegex(ValueError, "job_id"):
                self.store.put_file(
                    source, batch_id="batch-1", job_id="../escape",
                    artifact_type="video", content_type="video/mp4",
                )

    def test_missing_or_empty_file_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "empty.mp4"
            source.write_bytes(b"")
            with self.assertRaises(ArtifactStoreError):
                self.store.put_file(
                    source, batch_id="batch-1", job_id="job-1",
                    artifact_type="video", content_type="video/mp4",
                )


if __name__ == "__main__":
    unittest.main(verbosity=2)
