import unittest
from unittest.mock import patch
from pipeline.orchestrator import _run_with_activity

class StageLifecycleTests(unittest.TestCase):
    def test_success_emits_working_then_idle(self):
        with patch("pipeline.orchestrator.kirim_aktivitas") as telemetry:
            self.assertEqual(_run_with_activity("peneliti", lambda: 7), 7)
        self.assertEqual([c.args for c in telemetry.call_args_list], [("peneliti", "working"), ("peneliti", "idle")])

    def test_multiple_roles_receive_success_lifecycle(self):
        with patch("pipeline.orchestrator.kirim_aktivitas") as telemetry:
            self.assertEqual(_run_with_activity(("penulis", "penjaga"), lambda: "ok"), "ok")
        self.assertEqual([c.args for c in telemetry.call_args_list], [
            ("penulis", "working"), ("penjaga", "working"),
            ("penulis", "idle"), ("penjaga", "idle"),
        ])

    def test_exception_emits_working_then_error_and_reraises(self):
        def fail():
            raise ValueError("expected")
        with patch("pipeline.orchestrator.kirim_aktivitas") as telemetry:
            with self.assertRaisesRegex(ValueError, "expected"):
                _run_with_activity("peneliti", fail)
        self.assertEqual([c.args for c in telemetry.call_args_list], [("peneliti", "working"), ("peneliti", "error")])


    def test_manager_lifecycle_covers_successful_pipeline(self):
        from pipeline import orchestrator
        with patch("pipeline.orchestrator._jalankan", return_value={"status": "ok"}) as run:
            with patch("pipeline.orchestrator.kirim_aktivitas") as telemetry:
                result = orchestrator.jalankan()
        self.assertEqual(result, {"status": "ok"})
        run.assert_called_once()
        self.assertEqual([c.args for c in telemetry.call_args_list], [
            ("manajer", "working"), ("manajer", "idle")
        ])

    def test_manager_lifecycle_marks_error_when_setup_or_pipeline_fails(self):
        from pipeline import orchestrator
        with patch("pipeline.orchestrator._jalankan", side_effect=RuntimeError("expected")):
            with patch("pipeline.orchestrator.kirim_aktivitas") as telemetry:
                with self.assertRaisesRegex(RuntimeError, "expected"):
                    orchestrator.jalankan()
        self.assertEqual([c.args for c in telemetry.call_args_list], [
            ("manajer", "working"), ("manajer", "error")
        ])

if __name__ == "__main__":
    unittest.main()
