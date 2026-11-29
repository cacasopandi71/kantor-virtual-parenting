import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from pipeline.qc import VideoTidakLolos, periksa_video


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


if __name__ == "__main__":
    unittest.main()
