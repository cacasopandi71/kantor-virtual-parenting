import unittest

from scripts.build_editorial_review import build_editorial_review


class EditorialReviewTests(unittest.TestCase):
    def setUp(self):
        self.script = {"judul": "Membaca bersama", "adegan": [
            {"kata_kunci_visual": "Parent reading with child", "narasi": "Baca bersama."},
            {"kata_kunci_visual": "Child choosing a book", "narasi": "Biarkan anak memilih."},
        ]}
        self.bundle = {
            "job_id": "test-job",
            "assets": [
                {"role": "scene_footage", "path": "media/scene-01-footage.mp4"},
                {"role": "scene_footage", "path": "media/scene-02-footage.mp4"},
            ],
            "footage_provenance": [
                {"provider": "pixabay", "id": "1", "url": "https://pixabay.com/videos/id-1/", "pembuat": "creator", "lisensi": "Pixabay Content License"},
                {"provider": "pixabay", "id": "2", "url": "https://pixabay.com/videos/id-2/", "pembuat": "creator", "lisensi": "Pixabay Content License"},
            ],
        }

    def test_builds_per_scene_human_review_checklist(self):
        result = build_editorial_review(self.script, self.bundle)
        self.assertEqual(result["overall_status"], "pending_human_review")
        self.assertFalse(result["automated_validation"]["semantic_relevance_verified"])
        self.assertEqual(result["scenes"][0]["visual_keyword"], "Parent reading with child")
        self.assertIsNone(result["scenes"][0]["checks"]["visual_matches_script_keyword"])
        self.assertEqual(result["scenes"][1]["source"]["id"], "2")

    def test_rejects_scene_count_or_provenance_mismatch(self):
        self.bundle["footage_provenance"].pop()
        with self.assertRaisesRegex(ValueError, "count must match"):
            build_editorial_review(self.script, self.bundle)

    def test_rejects_incomplete_provenance(self):
        self.bundle["footage_provenance"][0]["url"] = "http://unsafe.example"
        with self.assertRaisesRegex(ValueError, "incomplete footage provenance"):
            build_editorial_review(self.script, self.bundle)

    def test_rejects_missing_scene_keyword(self):
        self.script["adegan"][0]["kata_kunci_visual"] = " "
        with self.assertRaisesRegex(ValueError, "missing visual keywords"):
            build_editorial_review(self.script, self.bundle)


if __name__ == "__main__":
    unittest.main()
