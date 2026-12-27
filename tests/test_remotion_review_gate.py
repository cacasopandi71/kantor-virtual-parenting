import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pipeline.remotion_review_gate import (
    RemotionReviewGateError,
    validate_remotion_review_gate,
)
from scripts.validate_remotion_publisher_handoff import script_digest


class RemotionReviewGateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.video = Path(self.tmp.name) / "pilot.mp4"
        self.video.write_bytes(b"x" * 100_001)
        self.script = {"id": "pilot", "scene": [{"text": "test"}]}
        self.qc = {
            "lolos": True, "codec": "h264", "width": 1080, "height": 1920,
            "fps": 30, "audio_codec": "aac", "sample_rate": 48000,
            "channels": 2, "duration_seconds": 25.472, "size_bytes": 100_001,
        }
        self.manifest = {
            "script": self.script,
            "production": {
                "renderer": "Remotion",
                "script_sha256": script_digest(self.script),
                "qa": {"kehangatan": 4, "akurasi": 4, "kesesuaian_usia": 4},
                "human_review": {"reviewed_by": "CEO", "reviewed_at": "2026-12-27T10:00:00+07:00"},
                "narration": {
                    "voice": "id-ID-ArdiNeural", "timing_quality": "estimated",
                    "timing_source": "measured audio duration", "audio_duration_seconds": 23.88,
                },
                "render_qc": dict(self.qc),
            },
        }

    def tearDown(self):
        self.tmp.cleanup()

    @patch("pipeline.remotion_review_gate.probe_video")
    def test_accepts_matching_remotion_manifest_and_actual_media(self, probe):
        probe.return_value = dict(self.qc)
        result = validate_remotion_review_gate(self.manifest, self.video)
        self.assertEqual(result, self.qc)
        probe.assert_called_once_with(self.video)

    @patch("pipeline.remotion_review_gate.probe_video")
    def test_non_remotion_path_is_unchanged_and_does_not_probe(self, probe):
        manifest = {"production": {"renderer": "Other"}}
        self.assertIsNone(validate_remotion_review_gate(manifest, self.video))
        probe.assert_not_called()

    @patch("pipeline.remotion_review_gate.probe_video")
    def test_rejects_script_checksum_mismatch(self, probe):
        self.manifest["production"]["script_sha256"] = "0" * 64
        with self.assertRaisesRegex(RemotionReviewGateError, "Checksum script"):
            validate_remotion_review_gate(self.manifest, self.video)
        probe.assert_not_called()

    @patch("pipeline.remotion_review_gate.probe_video")
    def test_rejects_low_qa_before_media_probe(self, probe):
        self.manifest["production"]["qa"]["akurasi"] = 3
        with self.assertRaisesRegex(RemotionReviewGateError, "akurasi"):
            validate_remotion_review_gate(self.manifest, self.video)
        probe.assert_not_called()

    @patch("pipeline.remotion_review_gate.probe_video")
    def test_rejects_changed_media_profile(self, probe):
        actual = dict(self.qc)
        actual["width"] = 720
        probe.return_value = actual
        with self.assertRaisesRegex(RemotionReviewGateError, "render_qc.width"):
            validate_remotion_review_gate(self.manifest, self.video)

    @patch("pipeline.remotion_review_gate.probe_video")
    def test_rejects_missing_estimated_timing_source(self, probe):
        self.manifest["production"]["narration"]["timing_source"] = ""
        with self.assertRaisesRegex(RemotionReviewGateError, "timing_source"):
            validate_remotion_review_gate(self.manifest, self.video)
        probe.assert_not_called()

    @patch("pipeline.remotion_review_gate.probe_video")
    def test_rejects_malformed_qa_container(self, probe):
        self.manifest["production"]["qa"] = []
        with self.assertRaisesRegex(RemotionReviewGateError, "production.qa"):
            validate_remotion_review_gate(self.manifest, self.video)
        probe.assert_not_called()

    @patch("pipeline.remotion_review_gate.probe_video")
    def test_rejects_non_iso_human_review_timestamp(self, probe):
        self.manifest["production"]["human_review"]["reviewed_at"] = "yesterday"
        with self.assertRaisesRegex(RemotionReviewGateError, "ISO-8601"):
            validate_remotion_review_gate(self.manifest, self.video)
        probe.assert_not_called()

    @patch("pipeline.remotion_review_gate.probe_video")
    def test_rejects_non_finite_audio_duration(self, probe):
        self.manifest["production"]["narration"]["audio_duration_seconds"] = float("nan")
        with self.assertRaisesRegex(RemotionReviewGateError, "audio_duration_seconds"):
            validate_remotion_review_gate(self.manifest, self.video)
        probe.assert_not_called()

    @patch("pipeline.remotion_review_gate.probe_video")
    def test_rejects_non_finite_recorded_render_duration(self, probe):
        self.manifest["production"]["render_qc"]["duration_seconds"] = float("nan")
        probe.return_value = dict(self.qc)
        with self.assertRaisesRegex(RemotionReviewGateError, "render_qc.duration_seconds"):
            validate_remotion_review_gate(self.manifest, self.video)

    @patch("pipeline.remotion_review_gate.probe_video")
    def test_rejects_falsey_malformed_production_container(self, probe):
        with self.assertRaisesRegex(RemotionReviewGateError, "production harus berupa objek"):
            validate_remotion_review_gate({"production": []}, self.video)
        probe.assert_not_called()

    @patch("pipeline.remotion_review_gate.probe_video")
    def test_rejects_malformed_narration_container(self, probe):
        self.manifest["production"]["narration"] = "invalid"
        with self.assertRaisesRegex(RemotionReviewGateError, "production.narration"):
            validate_remotion_review_gate(self.manifest, self.video)
        probe.assert_not_called()


if __name__ == "__main__":
    unittest.main()
