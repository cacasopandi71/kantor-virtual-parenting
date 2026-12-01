import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from pipeline.qc import VideoTidakLolos, periksa_video


def ffprobe_payload(fps="30/1", width=1080, height=1920):
    return {
        "streams": [
            {
                "codec_type": "video",
                "width": width,
                "height": height,
                "avg_frame_rate": fps,
                "r_frame_rate": "30/1",
            },
            {"codec_type": "audio"},
        ],
        "format": {"duration": "12.5"},
    }


class TestQC(unittest.TestCase):
    def test_file_tidak_ada_ditolak(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(VideoTidakLolos):
                periksa_video(Path(d) / "tidak-ada.mp4")

    def test_file_kecil_ditolak(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "kosong.mp4"
            p.write_bytes(b"x")
            with self.assertRaises(VideoTidakLolos):
                periksa_video(p)

    def _jalankan_qc(self, payload):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "video.mp4"
        path.write_bytes(b"x" * 2048)
        process = SimpleNamespace(
            returncode=0,
            stdout=json.dumps(payload),
            stderr="",
        )
        with patch("pipeline.qc.shutil.which", return_value="/usr/bin/ffprobe"), \
             patch("pipeline.qc.subprocess.run", return_value=process):
            return periksa_video(path)

    def test_video_1080x1920_30fps_lolos(self):
        hasil = self._jalankan_qc(ffprobe_payload())
        self.assertTrue(hasil["lolos"])
        self.assertEqual(hasil["fps"], 30.0)
        self.assertEqual((hasil["lebar"], hasil["tinggi"]), (1080, 1920))

    def test_video_24fps_ditolak(self):
        with self.assertRaisesRegex(VideoTidakLolos, "frame rate harus 30 fps"):
            self._jalankan_qc(ffprobe_payload(fps="24/1"))

    def test_video_tanpa_frame_rate_valid_ditolak(self):
        payload = ffprobe_payload(fps="0/0")
        payload["streams"][0]["r_frame_rate"] = "0/0"
        with self.assertRaisesRegex(VideoTidakLolos, "frame rate harus 30 fps"):
            self._jalankan_qc(payload)

    def test_resolusi_tidak_sesuai_ditolak(self):
        with self.assertRaisesRegex(VideoTidakLolos, "resolusi harus 1080x1920"):
            self._jalankan_qc(ffprobe_payload(width=1920, height=1080))


if __name__ == "__main__":
    unittest.main()
