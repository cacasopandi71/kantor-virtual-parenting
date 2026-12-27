import unittest

from pipeline.record_preview_decision import (
    KeputusanPreviewTidakSah,
    catat_keputusan,
)


class RecordPreviewDecisionTests(unittest.TestCase):
    def setUp(self):
        self.manifest = {
            "id": "pilot",
            "youtube_id": "yt-123",
            "preview_upload": {"status": "selesai"},
        }

    def test_approved_requires_public_status(self):
        status = {"privasi": "public", "unggah": "processed", "pemrosesan": "succeeded"}
        updated, action = catat_keputusan(self.manifest, "approved", "cacasopandi71", status, "2026-12-27T12:00:00+07:00")
        self.assertEqual(action, "dicatat")
        self.assertEqual(updated["preview_decision"]["verified_state"], "public")

    def test_approved_rejects_private_status(self):
        status = {"privasi": "private", "unggah": "processed", "pemrosesan": "succeeded"}
        with self.assertRaises(KeputusanPreviewTidakSah):
            catat_keputusan(self.manifest, "approved", "cacasopandi71", status, "2026-12-27T12:00:00+07:00")

    def test_rejected_requires_deleted_video(self):
        with self.assertRaises(KeputusanPreviewTidakSah):
            catat_keputusan(self.manifest, "rejected", "cacasopandi71", {"privasi": "private"}, "2026-12-27T12:00:00+07:00")
        updated, action = catat_keputusan(self.manifest, "rejected", "cacasopandi71", None, "2026-12-27T12:00:00+07:00")
        self.assertEqual(action, "dicatat")
        self.assertEqual(updated["preview_decision"]["verified_state"], "deleted")

    def test_decision_cannot_be_overwritten(self):
        approved = dict(self.manifest, preview_decision={"decision": "approved", "youtube_id": "yt-123"})
        with self.assertRaises(KeputusanPreviewTidakSah):
            catat_keputusan(approved, "rejected", "cacasopandi71", None, "2026-12-27T12:00:00+07:00")


if __name__ == "__main__":
    unittest.main()
