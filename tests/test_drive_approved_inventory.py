import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.inventory_drive_approved import build_inventory


class FakeDrive:
    def __init__(self, payload=b'{}'):
        self.payload = payload

    def unduh(self, file_id, path):
        Path(path).write_bytes(self.payload)


class TestApprovedDriveInventory(unittest.TestCase):
    def test_reports_incomplete_pair_without_download(self):
        files = [{"id": "v1", "name": "paket-1.mp4", "size": 100, "md5": "abc"}]
        report = build_inventory(files, FakeDrive())
        self.assertEqual(report["packages_total"], 1)
        self.assertFalse(report["packages"][0]["pair_complete"])
        self.assertIn("pasangan_mp4_json_tidak_lengkap", report["packages"][0]["checks"])

    def test_rejects_unknown_extension_as_invalid(self):
        report = build_inventory([{"id": "x", "name": "catatan.txt"}], FakeDrive())
        self.assertEqual(len(report["invalid_files"]), 1)
        self.assertEqual(report["packages_total"], 0)

    def test_validates_companion_metadata_and_declared_sha(self):
        import json
        content_id = "paket-2"
        manifest = {
            "id": content_id, "stage": "ceo", "status": "waiting",
            "video": {"file_id": "video-2", "sha256": "a" * 64, "md5": "abcd"}
        }
        files = [
            {"id": "video-2", "name": content_id + ".mp4", "size": 100, "md5": "abcd"},
            {"id": "json-2", "name": content_id + ".json", "size": len(json.dumps(manifest).encode()), "md5": "jsonmd5"},
        ]
        report = build_inventory(files, FakeDrive(json.dumps(manifest).encode()))
        item = report["packages"][0]
        self.assertTrue(item["pair_complete"])
        self.assertTrue(item["manifest_valid"])
        self.assertFalse(item["sha256_recomputed"])

    def test_flags_manifest_video_id_mismatch(self):
        import json
        manifest = {
            "id": "paket-3", "stage": "ceo", "status": "waiting",
            "video": {"file_id": "wrong-video", "sha256": "b" * 64}
        }
        files = [
            {"id": "video-3", "name": "paket-3.mp4", "size": 100, "md5": None},
            {"id": "json-3", "name": "paket-3.json", "size": len(json.dumps(manifest).encode()), "md5": None},
        ]
        item = build_inventory(files, FakeDrive(json.dumps(manifest).encode()))["packages"][0]
        self.assertFalse(item["manifest_valid"])
        self.assertIn("metadata_manifest_perlu_ditinjau", item["checks"])


if __name__ == "__main__":
    unittest.main()
