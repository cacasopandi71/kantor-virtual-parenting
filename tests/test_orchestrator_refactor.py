import sys
import types
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pipeline
from pipeline import orchestrator


class TestOrchestratorRefactor(unittest.TestCase):

    def test_job_id_stabil_dan_dinormalisasi(self):
        self.assertEqual(orchestrator._validasi_job_id("  batch-job-01  "), "batch-job-01")

    def test_job_id_kosong_ditolak(self):
        for value in ("", "   ", None, 123):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    orchestrator._validasi_job_id(value)

    def test_job_id_terlalu_panjang_ditolak(self):
        with self.assertRaises(ValueError):
            orchestrator._validasi_job_id("x" * 129)

    def test_job_id_control_character_ditolak(self):
        with self.assertRaises(ValueError):
            orchestrator._validasi_job_id("job\ninvalid")

    def test_drive_handoff_dipisahkan_dan_menyimpan_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest = {"id": "job-123"}
            final = {"id": "job-123", "status": "ok"}
            drive_module = types.ModuleType("pipeline.drive")
            drive_module.buat_drive_dari_env = unittest.mock.Mock(return_value="drive")
            with patch.dict(sys.modules, {"pipeline.drive": drive_module}), \
                 patch.object(pipeline, "drive", drive_module, create=True), \
                 patch.object(drive_module, "buat_drive_dari_env", return_value="drive") as make_drive, \
                 patch.object(orchestrator, "antar_ke_review", return_value=final) as handoff, \
                 patch.object(orchestrator, "simpan_manifes") as save_manifest, \
                 patch.object(orchestrator, "kirim_aktivitas") as activity:
                result = orchestrator._serahkan_ke_drive(
                    manifest, Path(tmp) / "video.mp4", {"menunggu": "folder-review"},
                    Path(tmp), "2026-12-04T05:00:00+07:00"
                )

            self.assertEqual(result, final)
            make_drive.assert_called_once_with()
            handoff.assert_called_once()
            save_manifest.assert_called_once_with(Path(tmp) / "job-123.json", final)
            self.assertEqual(
                [call.args for call in activity.call_args_list],
                [("arsip", "idle"), ("ceo", "waiting")]
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
