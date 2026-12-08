import json
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tools.refresh_status import refresh

WIB = timezone(timedelta(hours=7))
NOW = datetime(2026, 12, 1, 10, 0, tzinfo=WIB)


class RefreshStatusTests(unittest.TestCase):
    def test_refresh_module_entrypoint_is_importable(self):
        root = Path(__file__).resolve().parents[1]
        result = subprocess.run(
            [sys.executable, "-m", "tools.refresh_status", "--help"],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Bangun ulang status dashboard", result.stdout)

    def test_refresh_builds_dashboard_from_current_manifests(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifests = root / "manifests"
            manifests.mkdir()
            config = root / "drive.json"
            output = root / "private" / "status.json"
            output.parent.mkdir()

            config.write_text(
                json.dumps({"menunggu": "FOLDER_WAITING"}),
                encoding="utf-8",
            )
            manifest = {
                "id": "job-001",
                "title": "Judul video",
                "stage": "ceo",
                "status": "waiting",
                "updated_at": NOW.isoformat(),
                "note": "Menunggu persetujuan CEO",
                "url": "https://drive.google.com/file/d/file-001/view",
                "video": {
                    "file_id": "file-001",
                    "sha256": "a" * 64,
                    "md5": "b" * 32,
                },
            }
            (manifests / "job-001.json").write_text(
                json.dumps(manifest),
                encoding="utf-8",
            )

            snapshot = refresh(
                manifests,
                config,
                output,
                now=NOW,
            )
            saved = json.loads(output.read_text(encoding="utf-8"))

            self.assertEqual(snapshot, saved)
            self.assertEqual(snapshot["summary"]["waiting_total"], 1)
            self.assertEqual(snapshot["videos"][0]["status"], "waiting")
            self.assertEqual(
                snapshot["links"]["review_folder"],
                "https://drive.google.com/drive/folders/FOLDER_WAITING",
            )
            self.assertEqual(
                datetime.fromisoformat(snapshot["next_run_at"]),
                NOW + timedelta(minutes=15),
            )

            serialized = json.dumps(snapshot)
            for internal in ("file_id", "sha256", "md5", "approval"):
                self.assertNotIn(internal, serialized)

    def test_next_run_matches_quarter_hour_schedule(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifests = root / "manifests"
            manifests.mkdir()
            config = root / "drive.json"
            config.write_text("{}", encoding="utf-8")
            output = root / "status.json"

            snapshot = refresh(
                manifests,
                config,
                output,
                now=NOW + timedelta(minutes=7),
            )

            self.assertEqual(
                datetime.fromisoformat(snapshot["next_run_at"]),
                NOW + timedelta(minutes=15),
            )

    def test_uploaded_or_published_video_never_counts_as_ceo_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifests = root / "manifests"
            manifests.mkdir()
            config = root / "drive.json"
            config.write_text("{}", encoding="utf-8")
            output = root / "status.json"

            uploaded = {
                "id": "uploaded-001",
                "title": "Video sudah diunggah",
                "stage": "publisher",
                "status": "scheduled",
                "updated_at": NOW.isoformat(),
                "note": "PRIVATE dan siap dipublikasikan manual",
                "youtube_id": "yt-uploaded-001",
                "publikasi": {"status": "selesai"},
                "video": {"file_id": "file-001", "sha256": "a" * 64},
                "approval": {
                    "decision": "approved",
                    "file_id": "file-001",
                    "sha256": "a" * 64,
                    "decided_at": NOW.isoformat(),
                    "decided_by": "ceo@example.com",
                },
            }
            (manifests / "uploaded-001.json").write_text(
                json.dumps(uploaded), encoding="utf-8"
            )

            snapshot = refresh(manifests, config, output, now=NOW)
            self.assertEqual(snapshot["summary"]["waiting_total"], 0)
            self.assertEqual(snapshot["videos"][0]["status"], "scheduled")
            self.assertEqual(snapshot["videos"][0]["stage"], "publisher")
            self.assertEqual(snapshot["agents"]["ceo"]["note"], "0 video menunggu review")

    def test_refresh_fails_closed_for_invalid_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifests = root / "manifests"
            manifests.mkdir()
            config = root / "drive.json"
            config.write_text("{}", encoding="utf-8")
            (manifests / "bad.json").write_text(
                json.dumps({"id": "bad"}),
                encoding="utf-8",
            )
            output = root / "status.json"

            with self.assertRaises(Exception):
                refresh(manifests, config, output, now=NOW)

            self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
