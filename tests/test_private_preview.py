import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pipeline.private_preview import (
    PratinjauTidakSah,
    verifikasi_artifact,
    unggah_pratinjau_artifact,
)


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
        ref = description.split("(ref: ", 1)[1].split(")", 1)[0]
        self.videos[yid] = {"ref": ref, "privacy": "private"}
        return yid

    def status(self, yid):
        if self.override is not None:
            return self.override
        return {"privasi": "private", "unggah": "processed", "pemrosesan": "succeeded"}


class PrivatePreviewArtifactTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.video = self.root / "pilot.mp4"
        self.data = b"x" * 100_001
        self.video.write_bytes(self.data)
        self.manifest = {
            "id": "pilot",
            "title": "Pilot",
            "stage": "ceo",
            "status": "waiting",
            "video": {
                "filename": "pilot.mp4",
                "sha256": hashlib.sha256(self.data).hexdigest(),
                "size_bytes": len(self.data),
            },
            "production": {},
        }
        self.yt = FakeYT()
        self.saved = []

    def tearDown(self):
        self.tmp.cleanup()

    def save(self, m):
        self.saved.append(m)

    @patch("pipeline.private_preview.periksa_produksi", return_value=[])
    @patch("pipeline.private_preview.validate_remotion_review_gate")
    def test_artifact_identity_and_checksum_pass(self, gate, production):
        result = verifikasi_artifact(self.manifest, self.video)
        self.assertEqual(result, self.video)
        production.assert_called_once()

    @patch("pipeline.private_preview.periksa_produksi", return_value=[])
    @patch("pipeline.private_preview.validate_remotion_review_gate")
    def test_checksum_mismatch_is_rejected_before_upload(self, gate, production):
        bad = dict(self.manifest, video=dict(self.manifest["video"], sha256="0" * 64))
        with self.assertRaises(PratinjauTidakSah):
            verifikasi_artifact(bad, self.video)
        self.assertEqual(self.yt.uploads, 0)

    @patch("pipeline.private_preview.verifikasi_artifact")
    def test_uploads_private_and_persists_id(self, verify):
        updated, action = unggah_pratinjau_artifact(
            self.manifest, self.video, self.yt, self.save,
            "2026-12-27T12:00:00+07:00"
        )
        self.assertEqual(action, "diunggah_private")
        self.assertEqual(updated["youtube_id"], "yt-123")
        self.assertEqual(updated["preview_upload"]["privacy"], "private")
        self.assertEqual(self.yt.uploads, 1)
        self.assertEqual(len(self.saved), 3)
        verify.assert_called_once()

    @patch("pipeline.private_preview.verifikasi_artifact")
    def test_existing_upload_intent_never_uploads_twice(self, verify):
        m = dict(self.manifest, preview_upload={"status": "mengunggah", "ref": "kv-pilot"})
        with self.assertRaises(Exception):
            unggah_pratinjau_artifact(
                m, self.video, self.yt, self.save,
                "2026-12-27T12:00:00+07:00"
            )
        self.assertEqual(self.yt.uploads, 0)

    @patch("pipeline.private_preview.verifikasi_artifact")
    def test_non_private_status_is_rejected(self, verify):
        self.yt.override = {"privasi": "public", "unggah": "processed", "pemrosesan": "succeeded"}
        with self.assertRaises(Exception):
            unggah_pratinjau_artifact(
                self.manifest, self.video, self.yt, self.save,
                "2026-12-27T12:00:00+07:00"
            )
        self.assertEqual(self.yt.uploads, 1)


if __name__ == "__main__":
    unittest.main()
