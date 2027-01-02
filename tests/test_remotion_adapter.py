import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.remotion_adapter import classify_narration, stage_remotion_contract


class RemotionAdapterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.video = self.root / "clip.mp4"
        self.audio = self.root / "voice.wav"
        self.music = self.root / "music.wav"
        for path in (self.video, self.audio, self.music):
            path.write_bytes(b"synthetic-fixture-bytes")

    def tearDown(self):
        self.temp.cleanup()

    def _valid_probe(self, command, **kwargs):
        path = command[-1]
        stream = "video" if Path(path).suffix.lower() == ".mp4" else "audio"
        return subprocess.CompletedProcess(
            command, 0,
            stdout=json.dumps({"streams": [{"codec_type": stream}], "format": {"duration": "1.0"}}),
            stderr="",
        )

    def test_maps_existing_production_scene_shape_and_stages_local_assets(self):
        target = self.root / "staged"
        with patch("scripts.remotion_adapter.subprocess.run", side_effect=self._valid_probe):
            manifest = stage_remotion_contract(
                [{"klip": str(self.video), "audio": str(self.audio), "narasi": "Kalimat narasi uji"}],
                self.music,
                target,
            )
        self.assertEqual(manifest["scenes"][0]["narrationText"], "Kalimat narasi uji")
        self.assertEqual(manifest["scenes"][0]["footage"], "adapter-scene-0.mp4")
        self.assertEqual(manifest["scenes"][0]["visualKind"], "observe-child")
        self.assertTrue((target / manifest["scenes"][0]["footage"]).is_file())
        self.assertTrue((target / manifest["scenes"][0]["narration"]).is_file())
        self.assertTrue((target / manifest["music"]).is_file())

    def test_classifies_indonesian_parenting_actions_to_distinct_visuals(self):
        cases = {
            "Ajak anak memilih pakaian yang nyaman.": "choose-clothes",
            "Biarkan anak mencoba sendiri memasukkan tangan ke lengan baju.": "practice-dressing",
            "Saat anak kesulitan, dampingi dan tawarkan bantuan secukupnya.": "offer-help",
            "Hargai usaha anak dan apresiasi setiap kemajuan kecil.": "celebrate",
            "Orang tua mengamati anak bermain dengan tenang.": "observe-child",
        }
        for narration, expected in cases.items():
            with self.subTest(narration=narration):
                self.assertEqual(classify_narration(narration), expected)

    def test_adapter_emits_semantic_visual_kind_and_human_readable_action_label(self):
        scenes = [
            {"klip": str(self.video), "audio": str(self.audio), "narasi": "Ajak anak memilih pakaian."},
            {"klip": str(self.video), "audio": str(self.audio), "narasi": "Dampingi anak saat kesulitan."},
        ]
        with patch("scripts.remotion_adapter.subprocess.run", side_effect=self._valid_probe):
            manifest = stage_remotion_contract(scenes, self.music, self.root / "semantic-stage")
        self.assertEqual([s["visualKind"] for s in manifest["scenes"]], ["choose-clothes", "offer-help"])
        self.assertEqual([s["label"] for s in manifest["scenes"]], ["Pilih pakaian", "Dampingi seperlunya"])

    def test_rejects_empty_or_too_many_scenes(self):
        with patch("scripts.remotion_adapter.subprocess.run", side_effect=self._valid_probe):
            with self.assertRaises(ValueError):
                stage_remotion_contract([], self.music, self.root / "out")
            scenes = [{"klip": str(self.video), "audio": str(self.audio), "narasi": "x"}] * 7
            with self.assertRaises(ValueError):
                stage_remotion_contract(scenes, self.music, self.root / "out")

    def test_rejects_missing_and_unsupported_media_before_staging(self):
        bad = [{"klip": str(self.root / "missing.mp4"), "audio": str(self.audio), "narasi": "x"}]
        with patch("scripts.remotion_adapter.subprocess.run", side_effect=self._valid_probe):
            with self.assertRaises(ValueError):
                stage_remotion_contract(bad, self.music, self.root / "out")
            unsupported = self.root / "clip.mov"
            unsupported.write_bytes(b"not-supported")
            bad[0]["klip"] = str(unsupported)
            with self.assertRaises(ValueError):
                stage_remotion_contract(bad, self.music, self.root / "out")

    def test_rejects_nonempty_but_corrupt_media(self):
        corrupt = self.root / "corrupt.mp4"
        corrupt.write_bytes(b"not a valid mp4, but not empty")
        scenes = [{"klip": str(corrupt), "audio": str(self.audio), "narasi": "x"}]
        failure = subprocess.CalledProcessError(1, ["ffprobe"], stderr="invalid data")
        with patch("scripts.remotion_adapter.subprocess.run", side_effect=failure):
            with self.assertRaisesRegex(ValueError, "ffprobe validation failed"):
                stage_remotion_contract(scenes, self.music, self.root / "corrupt-stage")


if __name__ == "__main__":
    unittest.main()
