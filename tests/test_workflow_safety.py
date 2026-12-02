"""Safety contracts for production workflow activation gates."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class TestWorkflowSafety(unittest.TestCase):
    def test_youtube_publisher_requires_per_run_manual_approval(self):
        workflow = (ROOT / ".github/workflows/publisher-youtube.yml").read_text(
            encoding="utf-8"
        )
        self.assertNotIn("schedule:", workflow)
        self.assertNotIn("KVP_PUBLISHER_AUTOMATION_ARMED", workflow)
        self.assertIn("konfirmasi_unggah:", workflow)
        self.assertIn("default: false", workflow)
        self.assertIn("inputs.konfirmasi_unggah == true", workflow)
        self.assertIn("github.actor == 'cacasopandi71'", workflow)

    def test_scheduled_content_production_remains_opt_in(self):
        workflow = (ROOT / ".github/workflows/produksi-v8.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn("vars.ENABLE_AUTO_PRODUCTION == 'true'", workflow)

    def test_manual_publisher_without_approval_is_simulation_only(self):
        workflow = (ROOT / ".github/workflows/publisher-youtube.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn("inputs.konfirmasi_unggah != true", workflow)
        self.assertIn("python -m pipeline.publisher simulasi", workflow)
        self.assertIn("python -m pipeline.publisher unggah", workflow)

    def test_publisher_requires_expected_youtube_channel_variable(self):
        workflow = (ROOT / ".github/workflows/publisher-youtube.yml").read_text(
            encoding="utf-8"
        )
        publisher = (ROOT / "pipeline/publisher.py").read_text(encoding="utf-8")
        self.assertGreaterEqual(workflow.count("YT_EXPECTED_CHANNEL_ID"), 4)
        self.assertIn('os.environ["YT_EXPECTED_CHANNEL_ID"]', publisher)


if __name__ == "__main__":
    unittest.main()
