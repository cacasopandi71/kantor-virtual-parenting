import unittest

from scripts.create_edge_tts_word_cues import boundaries_to_cues, TICKS_PER_SECOND


class WordBoundaryCueTests(unittest.TestCase):
    def test_groups_words_using_real_offsets_and_durations(self):
        words = [
            {"text": "Ajak", "offset": 0, "duration": 2_000_000},
            {"text": "anak", "offset": 2_100_000, "duration": 2_000_000},
            {"text": "memilih", "offset": 4_200_000, "duration": 3_000_000},
            {"text": "pakaian.", "offset": 7_300_000, "duration": 3_000_000},
            {"text": "dengan", "offset": 11_000_000, "duration": 2_000_000},
        ]
        cues = boundaries_to_cues(words, fps=30, words_per_cue=4)
        self.assertEqual(cues[0]["text"], "Ajak anak memilih pakaian.")
        self.assertEqual(cues[0]["startFrame"], 0)
        self.assertEqual(cues[0]["durationFrames"], 31)
        self.assertEqual(cues[1]["text"], "dengan")
        self.assertEqual(cues[1]["startFrame"], 33)

    def test_rejects_missing_or_invalid_metadata(self):
        with self.assertRaises(ValueError):
            boundaries_to_cues([])
        with self.assertRaises(ValueError):
            boundaries_to_cues([{"text": "halo", "offset": -1, "duration": 10}])
        with self.assertRaises(ValueError):
            boundaries_to_cues([{"text": "", "offset": 0, "duration": 10}])

    def test_rejects_out_of_order_boundaries(self):
        with self.assertRaises(ValueError):
            boundaries_to_cues([
                {"text": "dua", "offset": 20, "duration": 10},
                {"text": "satu", "offset": 10, "duration": 10},
            ])


if __name__ == "__main__":
    unittest.main()
