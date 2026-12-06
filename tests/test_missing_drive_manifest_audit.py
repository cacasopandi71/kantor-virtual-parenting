import hashlib
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.audit_missing_drive_manifests import audit_missing_manifests


class FakeDrive:
    def __init__(self, payloads):
        self.payloads = payloads

    def unduh(self, file_id, path):
        Path(path).write_bytes(self.payloads[file_id])


class TestMissingManifestAudit(unittest.TestCase):
    def setUp(self):
        self.video = b"original video bytes"
        self.sha = hashlib.sha256(self.video).hexdigest()
        self.md5 = hashlib.md5(self.video, usedforsecurity=False).hexdigest()
        self.manifest = {
            "id": "target-1",
            "stage": "ceo",
            "status": "waiting",
            "video": {"file_id": "video-1", "sha256": self.sha, "md5": self.md5},
        }
        self.raw = json.dumps(self.manifest).encode()
        self.approved = [{
            "id": "video-1", "name": "target-1.mp4", "mime_type": "video/mp4",
            "size": len(self.video), "md5": self.md5,
        }]
        self.waiting = [{
            "id": "json-1", "name": "target-1.json", "mime_type": "application/json",
            "size": len(self.raw),
        }]
        self.drive = FakeDrive({"video-1": self.video, "json-1": self.raw})

    def test_finds_and_verifies_original_manifest(self):
        result = audit_missing_manifests(self.approved, self.waiting, self.drive, {"target-1"})
        item = result["results"][0]
        self.assertEqual(item["status"], "pasangan_asli_ditemukan_dan_checksum_valid")
        self.assertEqual(item["sha256_recomputed"], self.sha)

    def test_reports_manifest_absent_from_waiting_folder(self):
        result = audit_missing_manifests(self.approved, [], self.drive, {"target-1"})
        self.assertEqual(result["results"][0]["status"], "json_tidak_ditemukan_di_menunggu_review")

    def test_rejects_manifest_video_id_mismatch(self):
        bad = dict(self.manifest)
        bad["video"] = dict(self.manifest["video"], file_id="other-video")
        raw = json.dumps(bad).encode()
        self.waiting[0]["size"] = len(raw)
        self.drive.payloads["json-1"] = raw
        result = audit_missing_manifests(self.approved, self.waiting, self.drive, {"target-1"})
        self.assertEqual(result["results"][0]["status"], "json_ditemukan_tetapi_metadata_tidak_cocok")

    def test_rejects_duplicate_candidate_manifests(self):
        result = audit_missing_manifests(self.approved, self.waiting + [dict(self.waiting[0], id="json-2")], self.drive, {"target-1"})
        self.assertEqual(result["results"][0]["status"], "perlu_tinjauan")
        self.assertIn("duplikat_json_di_menunggu_review", result["results"][0]["checks"])


if __name__ == "__main__":
    unittest.main()
