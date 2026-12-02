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

if __name__ == "__main__":
    unittest.main()
