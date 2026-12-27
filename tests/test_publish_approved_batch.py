import json
import tempfile
import unittest
from pathlib import Path

from scripts.publish_approved_batch import pilih_kandidat


class TestPublishApprovedBatch(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def tulis(self, content_id, **fields):
        data = {"id": content_id, "stage": "publisher", "status": "approved"}
        data.update(fields)
        (self.root / f"{content_id}.json").write_text(
            json.dumps(data), encoding="utf-8"
        )

    def test_hanya_approved_baru_dan_pending_yang_dipilih(self):
        self.tulis("new-1")
        self.tulis(
            "pending-1",
            youtube_id="yt123",
            publikasi={"status": "menunggu_pemrosesan", "ref": "kv-pending-1"},
        )
        self.tulis(
            "inflight-1",
            publikasi={"status": "mengunggah", "ref": "kv-inflight-1"},
        )
        self.tulis(
            "done-1",
            youtube_id="yt456",
            publikasi={"status": "selesai", "ref": "kv-done-1"},
        )
        self.tulis("not-approved", status="review")
        chosen, remaining, skipped = pilih_kandidat(self.root)
        self.assertEqual(
            chosen,
            [("new-1", "unggah_baru"), ("pending-1", "lanjutkan_pemrosesan")],
        )
        self.assertEqual(remaining, [])
        self.assertIn(
            ("inflight-1", "perlu_rekonsiliasi_tidak_unggah_ulang"), skipped
        )
        self.assertIn(("done-1", "sudah_selesai"), skipped)

    def test_batas_maksimal_lima(self):
        for n in range(7):
            self.tulis(f"video-{n}")
        chosen, remaining, _ = pilih_kandidat(self.root, limit=5)
        self.assertEqual(len(chosen), 5)
        self.assertEqual(len(remaining), 2)

    def test_status_mengunggah_tidak_pernah_dipilih(self):
        self.tulis(
            "uncertain",
            publikasi={"status": "mengunggah", "ref": "kv-uncertain"},
        )
        chosen, _, skipped = pilih_kandidat(self.root)
        self.assertEqual(chosen, [])
        self.assertIn(
            ("uncertain", "perlu_rekonsiliasi_tidak_unggah_ulang"), skipped
        )

    def test_limit_di_luar_rentang_ditolak(self):
        with self.assertRaises(ValueError):
            pilih_kandidat(self.root, limit=6)


if __name__ == "__main__":
    unittest.main()
