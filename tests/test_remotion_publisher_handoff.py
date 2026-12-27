import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.validate_remotion_publisher_handoff import validate, script_digest, probe_video


class RemotionHandoffValidationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.video = Path(self.tmp.name) / "pilot.mp4"
        self.video.write_bytes(b"x" * 100_001)
        self.script = {
            "id": "pilot-001",
            "judul": "Belajar mandiri",
            "hook": "Mulai dari hal sederhana",
            "usia": "2-5 tahun",
            "pilar": "permainan_5_menit",
            "sumber": [{"id": "s1", "lembaga": "IDAI", "url": "https://www.idai.or.id/example"}],
            "adegan": [{"narasi": "Beri anak waktu mencoba.", "kata_kunci_visual": "parent and child", "klaim": []}],
        }
        self.evidence = {
            "id": "pilot-001",
            "title": "Belajar mandiri",
            "script_sha256": script_digest(self.script),
            "llm_provider": "gemini",
            "tts_provider": "edge_tts",
            "music_id": "none",
            "credits": "Ilustrasi original Remotion; narasi Edge-TTS",
            "clips": [{"provider": "remotion-generated", "id": "ParentingIllustratedShort", "url": "https://github.com/cacasopandi71/kantor-virtual-parenting/blob/main/remotion/ParentingIllustratedShort.tsx"}],
            "qa": {"kehangatan": 4, "akurasi": 5, "kesesuaian_usia": 4, "reviewed_by": "human-reviewer", "reviewed_at": "2026-12-27T10:00:00Z"},
        }
        self.metadata = {"fps": 30, "timingQuality": "estimated", "timingSource": "measured audio duration", "voice": "id-ID-ArdiNeural", "audioDurationSeconds": 23.88}

    def tearDown(self):
        self.tmp.cleanup()

    def test_accepts_complete_handoff_evidence(self):
        errors, digest = validate(self.evidence, self.script, self.metadata, self.video)
        self.assertEqual(errors, [])
        self.assertEqual(digest, self.evidence["script_sha256"])

    def test_rejects_missing_production_provenance(self):
        evidence = dict(self.evidence)
        evidence["music_id"] = ""
        evidence["clips"] = []
        errors, _ = validate(evidence, self.script, self.metadata, self.video)
        self.assertTrue(any("music_id" in e for e in errors))
        self.assertTrue(any("clips" in e for e in errors))

    def test_rejects_invented_or_unreviewed_qa(self):
        evidence = json.loads(json.dumps(self.evidence))
        evidence["qa"]["reviewed_by"] = ""
        evidence["qa"]["akurasi"] = 6
        errors, _ = validate(evidence, self.script, self.metadata, self.video)
        self.assertTrue(any("reviewed_by" in e for e in errors))
        self.assertTrue(any("akurasi" in e for e in errors))

    def test_rejects_script_checksum_mismatch(self):
        evidence = dict(self.evidence)
        evidence["script_sha256"] = "0" * 64
        errors, _ = validate(evidence, self.script, self.metadata, self.video)
        self.assertTrue(any("tidak cocok" in e for e in errors))

    def test_rejects_unknown_timing_quality(self):
        metadata = dict(self.metadata)
        metadata["timingQuality"] = "guaranteed"
        errors, _ = validate(self.evidence, self.script, metadata, self.video)
        self.assertTrue(any("timingQuality" in e for e in errors))

    def test_rejects_non_https_or_untraceable_asset_url(self):
        evidence = json.loads(json.dumps(self.evidence))
        evidence["clips"][0]["url"] = "file:///tmp/illustration.svg"
        errors, _ = validate(evidence, self.script, self.metadata, self.video)
        self.assertTrue(any("HTTPS" in e for e in errors))

    def test_rejects_invalid_narration_duration_and_missing_estimate_source(self):
        metadata = dict(self.metadata)
        metadata["audioDurationSeconds"] = float("nan")
        metadata["timingSource"] = ""
        errors, _ = validate(self.evidence, self.script, metadata, self.video)
        self.assertTrue(any("audioDurationSeconds" in e for e in errors))
        self.assertTrue(any("timingSource" in e for e in errors))

    def test_rejects_non_iso_human_review_timestamp(self):
        evidence = json.loads(json.dumps(self.evidence))
        evidence["qa"]["reviewed_at"] = "sometime yesterday"
        errors, _ = validate(evidence, self.script, self.metadata, self.video)
        self.assertTrue(any("ISO-8601" in e for e in errors))

    def test_probe_requires_exact_private_pipeline_media_profile(self):
        # Probe result is tested independently; no real media/network access.
        with patch("scripts.validate_remotion_publisher_handoff.subprocess.run") as run:
            run.return_value.stdout = json.dumps({
                "streams": [
                    {"codec_type": "video", "codec_name": "h264", "width": 1080, "height": 1920, "avg_frame_rate": "30/1"},
                    {"codec_type": "audio", "codec_name": "aac", "sample_rate": "48000", "channels": 2},
                ],
                "format": {"duration": "25.47"},
            })
            self.assertEqual(probe_video(self.video)["fps"], 30)


    def test_probe_rejects_missing_audio_stream(self):
        with patch("scripts.validate_remotion_publisher_handoff.subprocess.run") as run:
            run.return_value.stdout = json.dumps({
                "streams": [
                    {"codec_type": "video", "codec_name": "h264", "width": 1080, "height": 1920, "avg_frame_rate": "30/1"}
                ],
                "format": {"duration": "25.47"},
            })
            with self.assertRaisesRegex(ValueError, "video dan audio"):
                probe_video(self.video)

    def test_probe_rejects_non_finite_duration(self):
        with patch("scripts.validate_remotion_publisher_handoff.subprocess.run") as run:
            run.return_value.stdout = json.dumps({
                "streams": [
                    {"codec_type": "video", "codec_name": "h264", "width": 1080, "height": 1920, "avg_frame_rate": "30/1"},
                    {"codec_type": "audio", "codec_name": "aac", "sample_rate": "48000", "channels": 2},
                ],
                "format": {"duration": "NaN"},
            })
            with self.assertRaisesRegex(ValueError, "Durasi video tidak valid"):
                probe_video(self.video)

    def test_pilot_manifest_matches_production_contract(self):
        from pipeline.production import periksa_produksi, sha256_skrip
        root = Path(__file__).resolve().parents[1]
        manifest = json.loads((root / "remotion/pilot-handoff-manifest.json").read_text(encoding="utf-8"))
        source = json.loads((root / "remotion/pilot-source-script.json").read_text(encoding="utf-8"))
        evidence = json.loads((root / "remotion/pilot-production-evidence.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["stage"], "arsip")
        self.assertEqual(manifest["status"], "ok")
        self.assertEqual(manifest["production"]["script_sha256"], sha256_skrip(source))
        self.assertEqual(evidence["script_sha256"], sha256_skrip(source))
        self.assertEqual(periksa_produksi(manifest), [])
        self.assertEqual(manifest["production"]["qa"], {
            "kehangatan": 4, "akurasi": 4, "kesesuaian_usia": 4
        })


if __name__ == "__main__":
    unittest.main()
