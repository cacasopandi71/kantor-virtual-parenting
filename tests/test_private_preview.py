import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pipeline.private_preview import (
    PratinjauTidakSah,
    unggah_pratinjau,
)


class FakeDrive:
    def __init__(self, video, companion, folder="WAIT"):
        self.files = {
            "vid": {"name": "pilot.mp4", "parents": [folder], "trashed": False, "mimeType": "video/mp4", "data": video},
            "json": {"name": "pilot.json", "parents": [folder], "trashed": False, "mimeType": "application/json", "data": companion},
        }

    def info(self, file_id):
        f = self.files[file_id]
        return {k: f[k] for k in ("name", "parents", "trashed", "mimeType")}

    def unduh(self, file_id, path):
        Path(path).write_bytes(self.files[file_id]["data"])


class FakeYT:
    def __init__(self):
        self.uploads = 0
        self.videos = {}
        self.override = None

    def cari_ref(self, ref):
        found = [key for key, value in self.videos.items() if value["ref"] == ref]
        if len(found) > 1:
            raise AssertionError("duplicate")
        return found[0] if found else None

    def unggah(self, path, title, description, kategori="26", untuk_anak=False):
        self.uploads += 1
        yid = "yt-123"
        self.videos[yid] = {"ref": "kv-pilot", "privacy": "private"}
        return yid

    def status(self, yid):
        if self.override is not None:
            return self.override
        return {"privasi": "private", "unggah": "processed", "pemrosesan": "succeeded"}


class PrivatePreviewTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.video = b"x" * 100_001
        self.companion = {
            "id": "pilot",
            "stage": "ceo",
            "status": "waiting",
            "video": {"file_id": "vid", "sha256": hashlib.sha256(self.video).hexdigest()},
        }
        self.manifest = {
            "id": "pilot",
            "title": "Pilot",
            "stage": "ceo",
            "status": "waiting",
            "video": {"file_id": "vid", "sha256": hashlib.sha256(self.video).hexdigest()},
            "manifest_drive": {"file_id": "json"},
        }
        self.drive = FakeDrive(self.video, __import__("json").dumps(self.companion).encode())
        self.drive.files["vid"]["name"] = "pilot.mp4"
        self.drive.files["json"]["name"] = "pilot.json"
        self.yt = FakeYT()
        self.saved = []

    def tearDown(self):
        self.tmp.cleanup()

    def save(self, m):
        self.saved.append(m)

    @patch("pipeline.private_preview.periksa_produksi", return_value=[])
    @patch("pipeline.private_preview.validate_remotion_review_gate")
    def test_uploads_private_and_persists_id(self, gate, production):
        updated, action = unggah_pratinjau(
            self.manifest, self.drive, self.yt, {"menunggu": "WAIT"},
            self.root, self.save, "2026-12-27T12:00:00+07:00"
        )
        self.assertEqual(action, "diunggah_private")
        self.assertEqual(updated["youtube_id"], "yt-123")
        self.assertEqual(updated["preview_upload"]["privacy"], "private")
        self.assertEqual(self.yt.uploads, 1)
        self.assertEqual(len(self.saved), 3)

    @patch("pipeline.private_preview.periksa_produksi", return_value=[])
    @patch("pipeline.private_preview.validate_remotion_review_gate")
    def test_existing_upload_intent_never_uploads_twice(self, gate, production):
        m = dict(self.manifest, preview_upload={"status": "mengunggah", "ref": "kv-pilot"})
        with self.assertRaises(Exception):
            unggah_pratinjau(m, self.drive, self.yt, {"menunggu": "WAIT"}, self.root, self.save, "2026-12-27T12:00:00+07:00")
        self.assertEqual(self.yt.uploads, 0)

    @patch("pipeline.private_preview.periksa_produksi", return_value=[])
    @patch("pipeline.private_preview.validate_remotion_review_gate")
    def test_wrong_drive_folder_is_rejected(self, gate, production):
        self.drive.files["vid"]["parents"] = ["OTHER"]
        with self.assertRaises(PratinjauTidakSah):
            unggah_pratinjau(self.manifest, self.drive, self.yt, {"menunggu": "WAIT"}, self.root, self.save, "2026-12-27T12:00:00+07:00")
        self.assertEqual(self.yt.uploads, 0)

    @patch("pipeline.private_preview.periksa_produksi", return_value=[])
    @patch("pipeline.private_preview.validate_remotion_review_gate")
    def test_non_private_status_is_rejected(self, gate, production):
        self.yt.override = {"privasi": "public", "unggah": "processed", "pemrosesan": "succeeded"}
        with self.assertRaises(Exception):
            unggah_pratinjau(self.manifest, self.drive, self.yt, {"menunggu": "WAIT"}, self.root, self.save, "2026-12-27T12:00:00+07:00")
        self.assertEqual(self.yt.uploads, 1)


if __name__ == "__main__":
    unittest.main()
