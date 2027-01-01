import sys
import unittest
from unittest.mock import patch

from scripts.drive_bridge_preflight import main, summarize_health


def health():
    return {
        "status": "ok",
        "bridge": "kantor-virtual-drive-v1",
        "folders": {
            key: {
                "name": name,
                "mimeType": "application/vnd.google-apps.folder",
                "canAddChildren": writable,
            }
            for key, name, writable in (
                ("menunggu", "Menunggu-Review", True),
                ("disetujui", "Disetujui", True),
                ("ditolak", "Ditolak", True),
            )
        },
    }


class DriveBridgePreflightTests(unittest.TestCase):
    def test_accepts_read_only_health_result(self):
        result = summarize_health(health())
        self.assertEqual(result["result"], "PASS")
        self.assertEqual(result["mode"], "read-only")
        self.assertFalse(result["upload_performed"])
        self.assertFalse(result["drive_state_changed"])
        self.assertEqual(result["folders"]["menunggu"]["name"], "Menunggu-Review")

    def test_rejects_missing_or_wrong_bridge(self):
        data = health()
        data["bridge"] = "unexpected"
        with self.assertRaisesRegex(ValueError, "Identitas Bridge"):
            summarize_health(data)

    def test_rejects_non_folder_destination(self):
        data = health()
        data["folders"]["menunggu"]["mimeType"] = "application/pdf"
        with self.assertRaisesRegex(ValueError, "bukan folder"):
            summarize_health(data)

    def test_rejects_read_only_destination_without_write_capability(self):
        data = health()
        data["folders"]["menunggu"]["canAddChildren"] = False
        with self.assertRaisesRegex(ValueError, "tidak memiliki izin"):
            summarize_health(data)

    def test_missing_runtime_dependency_returns_blocked_without_traceback(self):
        with patch.dict(sys.modules, {"pipeline.drive": None}):
            with patch("builtins.print") as output:
                self.assertEqual(main(), 1)
        self.assertIn('"result": "BLOCKED"', output.call_args.args[0])
        self.assertIn('"upload_performed": false', output.call_args.args[0])
        self.assertIn('"drive_state_changed": false', output.call_args.args[0])

    def test_rejects_missing_folder(self):
        data = health()
        del data["folders"]["ditolak"]
        with self.assertRaisesRegex(ValueError, "tidak tersedia"):
            summarize_health(data)


if __name__ == "__main__":
    unittest.main()
