import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pipeline import suara


class EdgeTtsRetryTests(unittest.TestCase):
    def test_retries_after_transient_error_and_returns_valid_audio(self):
        calls = {"count": 0}

        async def fake_synthesis(text, path, voice, rate):
            calls["count"] += 1
            target = Path(path)
            if calls["count"] == 1:
                target.write_bytes(b"partial")
                raise ConnectionError("temporary disconnect")
            target.write_bytes(b"ID3" + (b"x" * 256))

        with tempfile.TemporaryDirectory() as temp_dir:
            output = Path(temp_dir) / "voice.mp3"
            with patch.object(suara, "_edge_tts_sintesis_async", side_effect=fake_synthesis):
                with patch.object(suara.time, "sleep") as sleep:
                    result = suara.edge_tts_sintesis("Tes bahasa Indonesia", output)

                self.assertEqual(result, output)
                self.assertEqual(calls["count"], 2)
                self.assertGreaterEqual(output.stat().st_size, suara.MIN_AUDIO_BYTES)
                sleep.assert_called_once_with(2)

    def test_removes_partial_audio_after_all_attempts_fail(self):
        calls = {"count": 0}

        async def always_fail(text, path, voice, rate):
            calls["count"] += 1
            Path(path).write_bytes(b"partial")
            raise ConnectionError("temporary disconnect")

        with tempfile.TemporaryDirectory() as temp_dir:
            output = Path(temp_dir) / "voice.mp3"
            with patch.object(suara, "_edge_tts_sintesis_async", side_effect=always_fail):
                with patch.object(suara.time, "sleep"):
                    with self.assertRaisesRegex(RuntimeError, "gagal setelah 2 percobaan"):
                        suara.edge_tts_sintesis("Tes bahasa Indonesia", output, max_attempts=2)

            self.assertEqual(calls["count"], 2)
            self.assertFalse(output.exists())

    def test_rejects_invalid_attempt_count(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            output = Path(temp_dir) / "voice.mp3"
            with self.assertRaises(ValueError):
                suara.edge_tts_sintesis("Tes", output, max_attempts=0)

    def test_rejects_empty_text(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            output = Path(temp_dir) / "voice.mp3"
            with self.assertRaises(ValueError):
                suara.edge_tts_sintesis("  ", output)


if __name__ == "__main__":
    unittest.main()
