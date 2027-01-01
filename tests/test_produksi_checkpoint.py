from __future__ import annotations

import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pipeline.job_checkpoint import JobCheckpoint
from pipeline.produksi import produksi_video


class Guard:
    def assert_active(self):
        return None


class TestProduksiCheckpoint(unittest.TestCase):
    def test_retry_reuses_verified_clip_and_audio_without_provider_calls(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            music_dir = root / "music"
            music_dir.mkdir()
            (music_dir / "track.mp3").write_bytes(b"music")
            workdir = root / "work"
            checkpoint_path = workdir / ".render-checkpoint.json"
            fingerprint = "a" * 64
            script = {
                "id": "job-1",
                "adegan": [{"kata_kunci_visual": "anak bermain", "narasi": "Narasi uji"}],
                "sumber": [],
            }
            calls = {"search": 0, "download": 0, "tts": 0, "render": 0}

            def search(_query, _used):
                calls["search"] += 1
                return {"id": "clip-1", "file_url": "https://example.invalid/clip.mp4",
                        "provider": "fixture"}

            def download(_url, destination):
                calls["download"] += 1
                Path(destination).write_bytes(b"verified clip bytes")
                return destination

            def tts(_chain, _text, destination):
                calls["tts"] += 1
                Path(destination).write_bytes(b"verified audio bytes")
                return "fixture-tts"

            def render(_scenes, video, work, **_kwargs):
                calls["render"] += 1
                Path(video).write_bytes(b"v" * 2048)
                (Path(work) / "sub.ass").write_text("[Script Info]", encoding="utf-8")
                digest = hashlib.sha256(Path(video).read_bytes()).hexdigest()
                return {"sha256": digest, "durasi": 5}

            def run(checkpoint):
                return produksi_video(
                    script, workdir, "music-1",
                    {"music-1": {"berkas": "track.mp3"}},
                    search, download, [("fixture-tts", lambda *_: None)],
                    folder_musik=music_dir, before_effect=lambda: None,
                    checkpoint=checkpoint,
                )

            with patch("pipeline.produksi.bangun_kredit", return_value={"music": "music-1"}), \
                 patch("pipeline.produksi.jalankan_rantai", side_effect=tts), \
                 patch("pipeline.produksi.rakit", side_effect=render):
                first = JobCheckpoint(checkpoint_path, job_id="job-1",
                                      fingerprint=fingerprint, guard=Guard())
                run(first)
                self.assertEqual(calls, {"search": 1, "download": 1, "tts": 1, "render": 1})

                second = JobCheckpoint(checkpoint_path, job_id="job-1",
                                       fingerprint=fingerprint, guard=Guard())
                run(second)
                self.assertEqual(calls, {"search": 1, "download": 1, "tts": 1, "render": 2})

                # A changed cached audio file must be regenerated, while the
                # independently verified footage remains reusable.
                (workdir / "suara0.mp3").write_bytes(b"tampered audio")
                third = JobCheckpoint(checkpoint_path, job_id="job-1",
                                      fingerprint=fingerprint, guard=Guard())
                run(third)
                self.assertEqual(calls, {"search": 1, "download": 1, "tts": 2, "render": 3})
                self.assertTrue(Path(first.path).is_file())


if __name__ == "__main__":
    unittest.main()
