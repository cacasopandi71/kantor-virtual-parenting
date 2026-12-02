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

    def test_youtube_processing_retry_is_bounded_and_reuses_saved_id(self):
        workflow = (ROOT / ".github/workflows/publisher-youtube.yml").read_text(
            encoding="utf-8"
        )
        publisher = (ROOT / "pipeline/publisher.py").read_text(encoding="utf-8")
        dashboard = (ROOT / "private/ceo-dashboard.html").read_text(encoding="utf-8")

        self.assertIn("for attempt in $(seq 1 15)", workflow)
        self.assertIn('"menunggu_pemrosesan"', workflow)
        self.assertIn('status_sebelumnya == "menunggu_pemrosesan"', publisher)
        self.assertIn('yid = m["youtube_id"]', publisher)
        self.assertIn('max_attempts=6', publisher)
        self.assertIn('v.status==="approved"&&v.stage==="publisher"', dashboard)
        self.assertIn('const resume=v.stage==="publisher"&&v.status==="approved";', dashboard)
        self.assertIn("Lanjutkan Pemrosesan YouTube", dashboard)
        self.assertIn("verifikasi pemrosesan perlu dilanjutkan", publisher)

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

    def test_drive_bridge_health_workflow_is_read_only_and_manual(self):
        workflow = (ROOT / ".github/workflows/drive-bridge-health.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn("workflow_dispatch:", workflow)
        self.assertNotIn("schedule:", workflow)
        self.assertIn("contents: read", workflow)
        self.assertIn("github.ref == 'refs/heads/main'", workflow)
        self.assertIn("github.actor == 'cacasopandi71'", workflow)
        self.assertIn('DRIVE_BRIDGE_URL: ${{ vars.DRIVE_BRIDGE_URL }}', workflow)
        self.assertIn('DRIVE_BRIDGE_SECRET: ${{ secrets.DRIVE_BRIDGE_SECRET }}', workflow)
        self.assertIn("DriveAppsScript().health()", workflow)
        self.assertNotIn("approve_and_move_pair", workflow)
        self.assertNotIn("create_upload", workflow)
        self.assertNotIn("delete_test_file", workflow)
        self.assertNotIn("publisher-youtube.yml", workflow)


if __name__ == "__main__":
    unittest.main()
