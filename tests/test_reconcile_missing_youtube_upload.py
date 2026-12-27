import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from scripts.reconcile_missing_youtube_upload import (
    KONFIRMASI,
    rekonsiliasi,
)


class RekonsiliasiMissingUploadTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "20261223-a9b8d5cc.json"
        self.manifest = {
            "id": "20261223-a9b8d5cc",
            "status": "approved",
            "publikasi": {
                "status": "mengunggah",
                "ref": "kv-20261223-a9b8d5cc",
                "mulai": "2026-12-27T06:08:09+07:00",
            },
        }
        self.path.write_text(json.dumps(self.manifest), encoding="utf-8")
        self.yt = Mock()
        self.yt.cari_ref.return_value = None

    def tearDown(self):
        self.tmp.cleanup()

    def test_not_found_records_audit_and_clears_only_inflight_state(self):
        result = rekonsiliasi(
            self.path, self.yt, KONFIRMASI, now="2026-12-27T08:00:00+07:00"
        )
        self.assertEqual(result["publikasi"], {
            "status": None, "ref": "kv-20261223-a9b8d5cc"
        })
        self.assertEqual(
            result["riwayat_rekonsiliasi"][-1]["hasil"],
            "tidak_ditemukan_di_seluruh_playlist_youtube",
        )
        self.assertEqual(result["status"], "approved")
        self.yt.cari_ref.assert_called_once_with("kv-20261223-a9b8d5cc")

    def test_confirmation_is_mandatory(self):
        before = self.path.read_text(encoding="utf-8")
        with self.assertRaises(ValueError):
            rekonsiliasi(self.path, self.yt, "ya")
        self.assertEqual(self.path.read_text(encoding="utf-8"), before)
        self.yt.cari_ref.assert_not_called()

    def test_found_video_stops_without_modifying_manifest(self):
        self.yt.cari_ref.return_value = "youtube-video-id"
        before = self.path.read_text(encoding="utf-8")
        with self.assertRaises(RuntimeError):
            rekonsiliasi(self.path, self.yt, KONFIRMASI)
        self.assertEqual(self.path.read_text(encoding="utf-8"), before)

    def test_api_failure_stops_without_modifying_manifest(self):
        self.yt.cari_ref.side_effect = RuntimeError("API unavailable")
        before = self.path.read_text(encoding="utf-8")
        with self.assertRaises(RuntimeError):
            rekonsiliasi(self.path, self.yt, KONFIRMASI)
        self.assertEqual(self.path.read_text(encoding="utf-8"), before)

    def test_existing_youtube_id_is_never_reset(self):
        self.manifest["youtube_id"] = "already-uploaded"
        self.path.write_text(json.dumps(self.manifest), encoding="utf-8")
        before = self.path.read_text(encoding="utf-8")
        with self.assertRaises(ValueError):
            rekonsiliasi(self.path, self.yt, KONFIRMASI)
        self.assertEqual(self.path.read_text(encoding="utf-8"), before)
        self.yt.cari_ref.assert_not_called()


if __name__ == "__main__":
    unittest.main()
