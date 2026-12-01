import base64
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline.suara import google_cloud_tts_sintesis, jalankan_rantai


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        import json
        return json.dumps(self.payload).encode("utf-8")


class GoogleCloudTtsTests(unittest.TestCase):
    def test_missing_api_key_fails_closed_without_network(self):
        with patch.dict(os.environ, {}, clear=True):
            with patch("pipeline.suara.urlopen") as request:
                with tempfile.TemporaryDirectory() as folder:
                    target = Path(folder) / "voice.mp3"
                    with self.assertRaisesRegex(RuntimeError, "GOOGLE_TTS_API_KEY"):
                        google_cloud_tts_sintesis("Halo", target)
                    request.assert_not_called()
                    self.assertFalse(target.exists())

    def test_writes_decoded_mp3_from_api_response(self):
        audio = b"ID3" + (b"x" * 256)
        payload = {"audioContent": base64.b64encode(audio).decode("ascii")}
        with patch.dict(os.environ, {"GOOGLE_TTS_API_KEY": "test-key"}):
            with patch("pipeline.suara.urlopen", return_value=FakeResponse(payload)) as request:
                with tempfile.TemporaryDirectory() as folder:
                    target = Path(folder) / "voice.mp3"
                    result = google_cloud_tts_sintesis("Halo, selamat pagi", target)
                    self.assertEqual(result, target)
                    self.assertEqual(target.read_bytes(), audio)
                    sent = request.call_args.args[0]
                    self.assertIn("texttospeech.googleapis.com", sent.full_url)
                    self.assertEqual(sent.method, "POST")
                    self.assertNotIn("test-key", str(sent.headers))

    def test_rejects_missing_or_invalid_audio_content(self):
        with patch.dict(os.environ, {"GOOGLE_TTS_API_KEY": "test-key"}):
            for payload in ({}, {"audioContent": "not base64!"}):
                with self.subTest(payload=payload):
                    with patch("pipeline.suara.urlopen", return_value=FakeResponse(payload)):
                        with tempfile.TemporaryDirectory() as folder:
                            target = Path(folder) / "voice.mp3"
                            with self.assertRaises(RuntimeError):
                                google_cloud_tts_sintesis("Halo", target)
                            self.assertFalse(target.exists())

    def test_tts_chain_falls_back_after_primary_exception(self):
        def primary_fails(text, path):
            raise TimeoutError("offline")

        def secondary_succeeds(text, path):
            Path(path).write_bytes(b"audio" * 64)

        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "voice.mp3"
            selected = jalankan_rantai(
                [("edge_tts", primary_fails), ("google_cloud_tts", secondary_succeeds)],
                "Halo", target
            )
            self.assertEqual(selected, "google_cloud_tts")
            self.assertTrue(target.is_file())
            self.assertGreaterEqual(target.stat().st_size, 128)

    def test_tts_chain_falls_back_if_primary_returns_without_file(self):
        def primary_returns_empty(text, path):
            return None

        def secondary_succeeds(text, path):
            Path(path).write_bytes(b"audio" * 64)

        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "voice.mp3"
            selected = jalankan_rantai(
                [("edge_tts", primary_returns_empty), ("google_cloud_tts", secondary_succeeds)],
                "Halo", target
            )
            self.assertEqual(selected, "google_cloud_tts")
            self.assertEqual(target.stat().st_size, 320)

    def test_tts_chain_removes_partial_primary_output_before_fallback(self):
        def primary_writes_partial_then_fails(text, path):
            Path(path).write_bytes(b"partial")
            raise TimeoutError("connection lost")

        def secondary_succeeds(text, path):
            self.assertFalse(Path(path).exists())
            Path(path).write_bytes(b"audio" * 64)

        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "voice.mp3"
            selected = jalankan_rantai(
                [("edge_tts", primary_writes_partial_then_fails), ("google_cloud_tts", secondary_succeeds)],
                "Halo", target
            )
            self.assertEqual(selected, "google_cloud_tts")
            self.assertEqual(target.stat().st_size, 320)

    def test_tts_chain_rejects_all_invalid_outputs_and_cleans_partial_file(self):
        def returns_tiny_file(text, path):
            Path(path).write_bytes(b"tiny")

        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "voice.mp3"
            with self.assertRaisesRegex(RuntimeError, "semua penyedia suara gagal"):
                jalankan_rantai([("edge_tts", returns_tiny_file)], "Halo", target)
            self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
