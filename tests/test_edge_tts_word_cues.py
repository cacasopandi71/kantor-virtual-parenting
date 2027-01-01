import unittest
from unittest.mock import patch
from types import SimpleNamespace

from scripts.create_edge_tts_word_cues import boundaries_to_cues, synthesize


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


class EdgeTtsStreamTests(unittest.IsolatedAsyncioTestCase):
    def fake_edge_tts(self, events):
        class FakeCommunicate:
            def __init__(self, text, voice, rate):
                self.args = (text, voice, rate)

            async def stream(self):
                for event in events:
                    yield event

        return SimpleNamespace(Communicate=FakeCommunicate)

    async def test_collects_audio_and_real_word_boundary_events(self):
        events = [
            {"type": "audio", "data": b"A" * 128},
            {"type": "WordBoundary", "data": {
                "text": "Halo", "offset": 0, "duration": 2_500_000,
            }},
            {"type": "audio", "data": b"B" * 128},
            {"type": "WordBoundary", "data": {
                "text": "dunia", "offset": 2_600_000, "duration": 2_000_000,
            }},
        ]
        with patch.dict("sys.modules", {"edge_tts": self.fake_edge_tts(events)}):
            audio, boundaries = await synthesize("Halo dunia", "id-ID-ArdiNeural", "+0%")

        self.assertEqual(audio, (b"A" * 128) + (b"B" * 128))
        self.assertEqual([item["text"] for item in boundaries], ["Halo", "dunia"])
        self.assertEqual(boundaries[1]["offset"], 2_600_000)

    async def test_returns_audio_with_empty_boundaries_for_explicit_fallback(self):
        events = [{"type": "audio", "data": b"x" * 256}]
        with patch.dict("sys.modules", {"edge_tts": self.fake_edge_tts(events)}):
            audio, boundaries = await synthesize("Halo", "id-ID-ArdiNeural", "+0%")
        self.assertEqual(audio, b"x" * 256)
        self.assertEqual(boundaries, [])

    async def test_refuses_stream_without_usable_audio(self):
        events = [{"type": "WordBoundary", "data": {
            "text": "Halo", "offset": 0, "duration": 1_000_000,
        }}]
        with patch.dict("sys.modules", {"edge_tts": self.fake_edge_tts(events)}):
            with self.assertRaisesRegex(RuntimeError, "no usable audio"):
                await synthesize("Halo", "id-ID-ArdiNeural", "+0%")


if __name__ == "__main__":
    unittest.main()
