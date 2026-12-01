"""Safety contracts for production workflow activation gates."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class TestWorkflowSafety(unittest.TestCase):
    def test_scheduled_youtube_publisher_requires_explicit_arming(self):
        workflow = (ROOT / ".github/workflows/publisher-youtube.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn("vars.KVP_PUBLISHER_AUTOMATION_ARMED == 'true'", workflow)
        self.assertIn("github.event_name == 'schedule'", workflow)

    def test_scheduled_content_production_remains_opt_in(self):
        workflow = (ROOT / ".github/workflows/produksi-v8.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn("vars.ENABLE_AUTO_PRODUCTION == 'true'", workflow)

    def test_manual_publisher_dispatch_is_simulation_only(self):
        workflow = (ROOT / ".github/workflows/publisher-youtube.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn("github.event_name == 'workflow_dispatch'", workflow)
        self.assertIn("github.event_name == 'schedule'", workflow)
        self.assertIn("python -m pipeline.publisher simulasi", workflow)


if __name__ == "__main__":
    unittest.main()
