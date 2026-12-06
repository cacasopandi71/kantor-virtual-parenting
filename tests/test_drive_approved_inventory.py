import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.inventory_drive_approved import build_inventory


class FakeDrive:
    def __init__(self, payloads):
        self.payloads = payloads

    def unduh(self, file_id, path):
        Path(path).write_bytes(self.payloads[file_id])


class TestApprovedDriveInventory(unittest.TestCase):
    def make_pair(self, status="waiting"):
        video_bytes = b"sample mp4 bytes"
        video_sha = hashlib.sha256(video_bytes).hexdigest()
        video_md5 = hashlib.md5(video_bytes, usedforsecurity=False).hexdigest()
        manifest = {
            "id": "paket-1", "stage": "ceo", "status": status,
            "video": {"file_id": "video-1", "sha256": video_sha, "md5": video_md5}
        }
        raw = json.dumps(manifest).encode()
        files = [
            {"id": "video-1", "name": "paket-1.mp4", "mime_type": "video/mp4",
             "size": len(video_bytes), "md5": video_md5},
            {"id": "json-1", "name": "paket-1.json", "mime_type": "application/json",
             "size": len(raw), "md5": hashlib.md5(raw, usedforsecurity=False).hexdigest()},
        ]
        return files, FakeDrive({"video-1": video_bytes, "json-1": raw})

    def test_reports_incomplete_pair_without_download(self):
        report = build_inventory([{"id": "v1", "name": "paket-1.mp4"}], FakeDrive({}))
        self.assertFalse(report["packages"][0]["pair_complete"])

    def test_rejects_unknown_extension(self):
        report = build_inventory([{"id": "x", "name": "catatan.txt"}], FakeDrive({}))
        self.assertEqual(report["invalid_files"][0]["reason"], "ekstensi_tidak_dikenali")

    def test_recomputes_actual_video_sha256_and_md5(self):
        files, drive = self.make_pair()
        item = build_inventory(files, drive)["packages"][0]
        self.assertTrue(item["manifest_valid"])
        self.assertTrue(item["video_checksum_valid"])
        self.assertIn("sha256_aktual_cocok", item["checks"])

    def test_detects_actual_video_checksum_mismatch(self):
        files, drive = self.make_pair()
        drive.payloads["video-1"] = b"different bytes"
        item = build_inventory(files, drive)["packages"][0]
        self.assertTrue(item["manifest_valid"])
        self.assertFalse(item["video_checksum_valid"])
        self.assertIn("sha256_aktual_tidak_cocok", item["checks"])

    def test_duplicate_pair_is_not_validated(self):
        files, drive = self.make_pair()
        files.append(dict(files[0], id="video-duplicate"))
        item = build_inventory(files, drive)["packages"][0]
        self.assertFalse(item["manifest_valid"])
        self.assertIn("duplikat_content_id_perlu_ditinjau", item["checks"])

    def test_rejects_wrong_mime_type(self):
        files, drive = self.make_pair()
        files[0]["mime_type"] = "application/octet-stream"
        item = build_inventory(files, drive)["packages"][0]
        self.assertFalse(item["manifest_valid"])


if __name__ == "__main__":
    unittest.main()
