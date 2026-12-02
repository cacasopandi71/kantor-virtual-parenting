"""Safety contracts for production workflow activation gates."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class TestWorkflowSafety(unittest.TestCase):
    def test_youtube_publisher_requires_signed_dashboard_approval(self):
        workflow = (ROOT / ".github/workflows/publisher-youtube.yml").read_text(
            encoding="utf-8"
        )
        self.assertNotIn("schedule:", workflow)
        self.assertNotIn("KVP_PUBLISHER_AUTOMATION_ARMED", workflow)
        self.assertIn("content_id:", workflow)
        self.assertIn("required: true", workflow)
        self.assertIn("CEO_APPROVAL_SIGNING_SECRET", workflow)
        self.assertIn("github.actor == 'cacasopandi71'", workflow)
        self.assertIn("--id \"$CONTENT_ID\"", workflow)

    def test_scheduled_content_production_remains_opt_in(self):
        workflow = (ROOT / ".github/workflows/produksi-v8.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn("vars.ENABLE_AUTO_PRODUCTION == 'true'", workflow)

    def test_publisher_has_no_manual_bypass_and_only_targets_approved_id(self):
        workflow = (ROOT / ".github/workflows/publisher-youtube.yml").read_text(
            encoding="utf-8"
        )
        self.assertNotIn("konfirmasi_unggah", workflow)
        self.assertNotIn("python -m pipeline.publisher simulasi", workflow)
        self.assertIn("python -m pipeline.publisher unggah", workflow)
        self.assertIn("CEO_APPROVAL_SIGNING_SECRET", workflow)
        self.assertIn("needs: validasi", workflow)

    def test_publisher_requires_expected_youtube_channel_variable(self):
        workflow = (ROOT / ".github/workflows/publisher-youtube.yml").read_text(
            encoding="utf-8"
        )
        publisher = (ROOT / "pipeline/publisher.py").read_text(encoding="utf-8")
        self.assertGreaterEqual(workflow.count("YT_EXPECTED_CHANNEL_ID"), 4)
        self.assertIn('os.environ["YT_EXPECTED_CHANNEL_ID"]', publisher)


if __name__ == "__main__":
    unittest.main()
