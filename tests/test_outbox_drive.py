import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from pipeline.outbox_drive import (
    DriveHandoffError,
    build_drive_handoff_processor,
)


VIDEO = b"verified mock mp4 bytes"
PRODUCTION = {
    "script_sha256": "a" * 64,
    "llm_provider": "test-provider",
    "tts_provider": "edge_tts",
    "music_id": "music-1",
    "credits": "licensed",
    "qa": {"kehangatan": 5, "akurasi": 5, "kesesuaian_usia": 5},
    "clips": [{"provider": "pexels", "id": "clip-1",
               "url": "https://www.pexels.com/video/clip-1/"}],
}


class FakeArtifactStore:
    def __init__(self, content=VIDEO):
        self.content = content
        self.calls = []

    def get_file(self, ref, destination):
        self.calls.append((ref, destination))
        Path(destination).write_bytes(self.content)
        return Path(destination)


class FakeDrive:
    def __init__(self, fail_name=None):
        self.files = {}
        self.fail_name = fail_name
        self.calls = []

    def unggah(self, path, folder, name, description="", guard=None):
        path = Path(path)
        self.calls.append((name, folder, guard))
        if name == self.fail_name:
            raise RuntimeError("mock upload failure")
        content = path.read_bytes()
        digest = hashlib.sha256(content).hexdigest()
        # Mirrors the stable name/content idempotency contract of the bridge.
        key = (folder, name, digest)
        if key not in self.files:
            self.files[key] = f"drive-{len(self.files) + 1}"
        return {
            "id": self.files[key],
            "md5": hashlib.md5(content, usedforsecurity=False).hexdigest(),
            "reused": len([x for x in self.files if x == key]) > 1,
        }


class Guard:
    def __init__(self):
        self.calls = 0
        self.active = True

    def assert_active(self):
        self.calls += 1
        if not self.active:
            raise RuntimeError("lease lost")


def make_event():
    sha = hashlib.sha256(VIDEO).hexdigest()
    md5 = hashlib.md5(VIDEO, usedforsecurity=False).hexdigest()
    return {
        "event_type": "drive_review_handoff",
        "payload": {
            "artifact_type": "video",
            "qc_passed": True,
            "artifact_ref": {
                "uri": f"s3://bucket/jobs/batch-1/job-1/video/{sha}",
                "bucket": "bucket",
                "key": f"jobs/batch-1/job-1/video/{sha}",
                "sha256": sha, "md5": md5, "size": len(VIDEO),
                "content_type": "video/mp4",
            },
            "manifest": {
                "id": "job-1", "title": "Judul uji", "stage": "arsip",
                "status": "ok", "updated_at": "2026-12-04T05:00:00+07:00",
                "production": PRODUCTION,
            },
        },
    }


class TestOutboxDriveProcessor(unittest.TestCase):
    def test_upload_video_and_manifest_and_return_receipt(self):
        store, drive, guard = FakeArtifactStore(), FakeDrive(), Guard()
        processor = build_drive_handoff_processor(store, drive, "WAITING")
        receipt = processor(make_event(), guard)
        self.assertEqual(len(drive.calls), 2)
        self.assertEqual([x[0] for x in drive.calls], ["job-1.mp4", "job-1.json"])
        self.assertTrue(all(x[2] is guard for x in drive.calls))
        self.assertEqual(receipt["manifest_id"], "job-1")
        self.assertEqual(receipt["video_file_id"], "drive-1")
        self.assertEqual(receipt["manifest_file_id"], "drive-2")
        self.assertEqual(receipt["sha256"], hashlib.sha256(VIDEO).hexdigest())
        self.assertGreaterEqual(guard.calls, 4)
        self.assertEqual(len(store.calls), 1)

    def test_retry_reuses_same_drive_files(self):
        store, drive = FakeArtifactStore(), FakeDrive()
        processor = build_drive_handoff_processor(store, drive, "WAITING")
        first = processor(make_event(), Guard())
        second = processor(make_event(), Guard())
        self.assertEqual(first["video_file_id"], second["video_file_id"])
        self.assertEqual(first["manifest_file_id"], second["manifest_file_id"])
        self.assertEqual(len(drive.files), 2)

    def test_retry_uses_stable_outbox_timestamp_for_manifest_bytes(self):
        store, drive = FakeArtifactStore(), FakeDrive()
        processor = build_drive_handoff_processor(store, drive, "WAITING")
        event = make_event()
        event["created_at"] = "2026-12-04T05:01:00+07:00"
        first = processor(event, Guard())
        second = processor(event, Guard())
        self.assertEqual(first["manifest_file_id"], second["manifest_file_id"])
        manifest_key = next(key for key in drive.files if key[1] == "job-1.json")
        self.assertEqual(len(drive.files), 2)
        self.assertEqual(manifest_key[2], hashlib.sha256(
            json.dumps(
                dict(event["payload"]["manifest"], stage="ceo", status="waiting",
                     note="Menunggu persetujuan CEO", updated_at=event["created_at"],
                     url="https://drive.google.com/file/d/drive-1/view",
                     video={"file_id": "drive-1", "sha256": hashlib.sha256(VIDEO).hexdigest(),
                            "md5": hashlib.md5(VIDEO, usedforsecurity=False).hexdigest()}),
                ensure_ascii=False, indent=2,
            ).encode("utf-8") + bytes([10])
        ).hexdigest())

    def test_bad_checksum_fails_before_drive_upload(self):
        store, drive = FakeArtifactStore(b"tampered"), FakeDrive()
        processor = build_drive_handoff_processor(store, drive, "WAITING")
        with self.assertRaisesRegex(DriveHandoffError, "Checksum/ukuran"):
            processor(make_event(), Guard())
        self.assertEqual(drive.calls, [])

    def test_unsafe_job_id_fails_before_artifact_or_drive_access(self):
        store, drive = FakeArtifactStore(), FakeDrive()
        event = make_event()
        event["payload"]["manifest"]["id"] = "../outside"
        processor = build_drive_handoff_processor(store, drive, "WAITING")
        with self.assertRaisesRegex(DriveHandoffError, "ID job tidak aman"):
            processor(event, Guard())
        self.assertEqual(store.calls, [])
        self.assertEqual(drive.calls, [])

    def test_missing_qc_success_marker_fails_closed(self):
        store, drive = FakeArtifactStore(), FakeDrive()
        event = make_event()
        event["payload"].pop("qc_passed")
        processor = build_drive_handoff_processor(store, drive, "WAITING")
        with self.assertRaisesRegex(DriveHandoffError, "penanda QC berhasil"):
            processor(event, Guard())
        self.assertEqual(store.calls, [])
        self.assertEqual(drive.calls, [])

    def test_invalid_artifact_type_fails_closed(self):
        store, drive = FakeArtifactStore(), FakeDrive()
        event = make_event()
        event["payload"]["artifact_type"] = "thumbnail"
        processor = build_drive_handoff_processor(store, drive, "WAITING")
        with self.assertRaisesRegex(DriveHandoffError, "artefak video"):
            processor(event, Guard())
        self.assertEqual(store.calls, [])
        self.assertEqual(drive.calls, [])

    def test_manifest_upload_failure_leaves_video_for_idempotent_retry(self):
        store, drive = FakeArtifactStore(), FakeDrive(fail_name="job-1.json")
        processor = build_drive_handoff_processor(store, drive, "WAITING")
        with self.assertRaisesRegex(RuntimeError, "mock upload failure"):
            processor(make_event(), Guard())
        self.assertEqual(len(drive.files), 1)
        drive.fail_name = None
        receipt = processor(make_event(), Guard())
        self.assertEqual(receipt["video_file_id"], "drive-1")
        self.assertEqual(len(drive.files), 2)

    def test_lease_loss_before_first_drive_upload_prevents_side_effect(self):
        store, drive = FakeArtifactStore(), FakeDrive()
        guard = Guard()
        original = guard.assert_active

        def lose_after_download():
            if guard.calls >= 2:
                guard.active = False
            original()

        guard.assert_active = lose_after_download
        processor = build_drive_handoff_processor(store, drive, "WAITING")
        with self.assertRaisesRegex(RuntimeError, "lease lost"):
            processor(make_event(), guard)
        self.assertEqual(drive.calls, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
