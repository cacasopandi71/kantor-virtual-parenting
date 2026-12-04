from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pipeline import neon_render_qc


class Guard:
    def __init__(self):
        self.calls = 0
    def assert_active(self):
        self.calls += 1


class FakeRouter:
    def __init__(self, *args, **kwargs):
        pass
    def tanya(self, *args, **kwargs):
        return "ok", "fake-provider"


class TestNeonRenderQC(unittest.TestCase):
    def test_render_qc_is_drive_free_and_lease_fenced(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "sources.json"
            licenses = root / "licenses.json"
            source.write_text("[]", encoding="utf-8")
            licenses.write_text(json.dumps({"music-1": {"berkas": "music.mp3"}}), encoding="utf-8")
            work_root = root / "work"
            video = work_root / "job-1" / "job-1.mp4"
            subtitle = work_root / "job-1" / "sub.ass"
            guard = Guard()

            brief = {
                "topik": "Topik", "pilar": "Religius", "usia": "2-5 tahun",
                "sudut_bahasan": "Sudut", "poin_berdasar_sumber": [],
                "hal_yang_harus_dihindari": [], "penyedia": "fake-provider",
            }
            guarded = {
                "skrip": {"id": "job-1", "judul": "Judul", "adegan": []},
                "script_sha256": "a" * 64, "penulis": "fake-provider",
                "qa": {"kehangatan": 5, "akurasi": 5, "kesesuaian_usia": 5},
            }

            def fake_production(*args, **kwargs):
                video.parent.mkdir(parents=True, exist_ok=True)
                video.write_bytes(b"synthetic-video")
                subtitle.write_text("[Script Info]", encoding="utf-8")
                kwargs["before_effect"]()
                return {
                    "video_path": str(video),
                    "production": {"tts_provider": "fake", "music_id": "music-1"},
                }

            with patch.dict(os.environ, {"MUSIC_ID": "music-1"}), \
                 patch.object(neon_render_qc, "bangun_rantai", return_value=["fake"]), \
                 patch.object(neon_render_qc, "Router", FakeRouter), \
                 patch.object(neon_render_qc, "teliti", return_value=brief), \
                 patch.object(neon_render_qc, "jaga_skrip", return_value=guarded), \
                 patch.object(neon_render_qc, "produksi_video", side_effect=fake_production), \
                 patch.object(neon_render_qc, "periksa_video", return_value={"lolos": True}):
                result = neon_render_qc.render_qc_job(
                    {"job_id": "job-1", "topic": "Topik", "pillar": "Religius", "age": "2-5 tahun"},
                    guard, sumber_path=source, musik_path=licenses, work_root=work_root,
                )

            self.assertTrue(result["qc_passed"])
            self.assertEqual(result["manifest"]["id"], "job-1")
            self.assertTrue(result["qc"]["subtitle_ass"])
            self.assertGreaterEqual(guard.calls, 5)
            self.assertNotIn("drive_url", result)

    def test_rejects_existing_workdir_instead_of_overwriting(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            work = root / "work" / "job-1"
            work.mkdir(parents=True)
            (work / "partial.mp4").write_bytes(b"partial")
            source = root / "sources.json"
            licenses = root / "licenses.json"
            source.write_text("[]", encoding="utf-8")
            licenses.write_text('{"music-1": {"berkas": "music.mp3"}}', encoding="utf-8")
            with patch.dict(os.environ, {"MUSIC_ID": "music-1"}):
                with self.assertRaises(neon_render_qc.NeonRenderQCError):
                    neon_render_qc.render_qc_job(
                        {"job_id": "job-1"}, Guard(),
                        sumber_path=source, musik_path=licenses, work_root=root / "work",
                    )


if __name__ == "__main__":
    unittest.main()
