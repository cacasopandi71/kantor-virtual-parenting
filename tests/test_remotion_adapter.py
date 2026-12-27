import subprocess
import tempfile
import unittest
from pathlib import Path

from scripts.remotion_adapter import stage_remotion_contract


class RemotionAdapterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.video = self.root / "clip.mp4"
        self.audio = self.root / "voice.wav"
        self.music = self.root / "music.wav"
        subprocess.run([
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", "color=c=blue:s=160x284:r=30",
            "-t", "1", "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p",
            str(self.video),
        ], check=True, capture_output=True)
        for path, frequency in ((self.audio, "440"), (self.music, "220")):
            subprocess.run([
                "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                "-f", "lavfi", "-i", f"sine=frequency={frequency}:sample_rate=48000",
                "-t", "1", "-c:a", "pcm_s16le", str(path),
            ], check=True, capture_output=True)

    def tearDown(self):
        self.temp.cleanup()

    def test_maps_existing_production_scene_shape_and_stages_local_assets(self):
        target = self.root / "staged"
        manifest = stage_remotion_contract(
            [{"klip": str(self.video), "audio": str(self.audio), "narasi": "Kalimat narasi uji"}],
            self.music,
            target,
        )
        self.assertEqual(manifest["scenes"][0]["narrationText"], "Kalimat narasi uji")
        self.assertEqual(manifest["scenes"][0]["footage"], "adapter-scene-0.mp4")
        self.assertTrue((target / manifest["scenes"][0]["footage"]).is_file())
        self.assertTrue((target / manifest["scenes"][0]["narration"]).is_file())
        self.assertTrue((target / manifest["music"]).is_file())

    def test_rejects_empty_or_too_many_scenes(self):
        with self.assertRaises(ValueError):
            stage_remotion_contract([], self.music, self.root / "out")
        scenes = [{"klip": str(self.video), "audio": str(self.audio), "narasi": "x"}] * 7
        with self.assertRaises(ValueError):
            stage_remotion_contract(scenes, self.music, self.root / "out")

    def test_rejects_missing_and_unsupported_media_before_staging(self):
        bad = [{"klip": str(self.root / "missing.mp4"), "audio": str(self.audio), "narasi": "x"}]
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
        with self.assertRaisesRegex(ValueError, "ffprobe validation failed"):
            stage_remotion_contract(scenes, self.music, self.root / "corrupt-stage")


if __name__ == "__main__":
    unittest.main()
