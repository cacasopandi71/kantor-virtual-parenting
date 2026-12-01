import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tools.readonly_diagnostics import check_drive, check_pixabay, check_youtube


class FakeDrive:
    def __init__(self, url=None, secret=None):
        self.calls = []

    def health(self):
        self.calls.append(("health",))
        return {"ok": True}

    def folder_info(self, folder_id):
        self.calls.append(("folder_info", folder_id))
        return {"id": folder_id}


class FakeExecute:
    def execute(self, **kwargs):
        return {"items": [{"id": "channel"}]}


class FakeChannels:
    def list(self, **kwargs):
        return FakeExecute()


class FakeService:
    def channels(self):
        return FakeChannels()


class FakeYouTube:
    def __init__(self, *credentials):
        self.s = FakeService()
        self.checked = []

    def status(self, video_id):
        self.checked.append(video_id)
        return {"privasi": "private", "unggah": "processed"}


class ReadOnlyDiagnosticsTests(unittest.TestCase):
    def test_missing_credentials_skip_without_constructing_clients(self):
        state, _ = check_drive(env={}, adapter_cls=lambda **kwargs: self.fail("no Drive call"))
        self.assertEqual(state, "SKIP")
        state, _ = check_youtube(env={}, youtube_cls=lambda *args: self.fail("no YouTube call"))
        self.assertEqual(state, "SKIP")
        state, _ = check_pixabay(env={}, fetch_json=lambda *args: self.fail("no Pixabay call"))
        self.assertEqual(state, "SKIP")

    def test_drive_checks_health_and_folder_metadata_only(self):
        with tempfile.TemporaryDirectory() as folder:
            cfg = Path(folder) / "drive.json"
            cfg.write_text(json.dumps({
                "menunggu": "folder-a",
                "disetujui": "folder-b",
                "ditolak": "folder-c",
                "pemilik": "folder-d",
            }), encoding="utf-8")
            calls = []

            class Drive(FakeDrive):
                def __init__(self, **kwargs):
                    super().__init__(**kwargs)
                    self.calls = calls

                def health(self):
                    self.calls.append(("health",))
                    return {"ok": True}

                def folder_info(self, folder_id):
                    self.calls.append(("folder_info", folder_id))
                    return {"id": folder_id}

            state, detail = check_drive(
                env={"DRIVE_BRIDGE_URL": "https://script.google.com/macros/s/test/exec",
                     "DRIVE_BRIDGE_SECRET": "dummy"},
                config_path=cfg,
                adapter_cls=Drive,
            )
            self.assertEqual(state, "OK")
            self.assertIn("3", detail)
            self.assertEqual(len(calls), 4)
            self.assertEqual(calls[0], ("health",))
            self.assertTrue(all(call[0] == "folder_info" for call in calls[1:]))

    def test_youtube_reads_channel_and_known_video_statuses(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "one.json").write_text(json.dumps({"youtube_id": "video-1"}), encoding="utf-8")
            (root / "two.json").write_text(json.dumps({"youtube_id": "video-2"}), encoding="utf-8")
            state, detail = check_youtube(
                env={"YT_CLIENT_ID": "id", "YT_CLIENT_SECRET": "secret", "YT_REFRESH_TOKEN": "refresh"},
                manifests_dir=root,
                youtube_cls=FakeYouTube,
            )
            self.assertEqual(state, "OK")
            self.assertIn("2 status video dapat dibaca", detail)

    def test_youtube_video_not_visible_on_owner_channel_is_not_called_deleted(self):
        class OtherChannelVideo(FakeYouTube):
            def status(self, video_id):
                self.checked.append(video_id)
                return None

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "other-channel.json").write_text(
                json.dumps({"youtube_id": "video-on-another-channel"}), encoding="utf-8"
            )
            state, detail = check_youtube(
                env={"YT_CLIENT_ID": "id", "YT_CLIENT_SECRET": "secret", "YT_REFRESH_TOKEN": "refresh"},
                manifests_dir=root,
                youtube_cls=OtherChannelVideo,
            )
            self.assertEqual(state, "OK")
            self.assertIn("tidak terlihat pada kanal ini", detail)
            self.assertIn("dapat berasal dari kanal lain", detail)
            self.assertIn("bukan asumsi video terhapus", detail)

    def test_pixabay_performs_single_read_only_search_request(self):
        calls = []

        def fake_fetch(url, headers):
            calls.append((url, headers))
            return {"totalHits": 8, "hits": [{"id": 1}]}

        state, detail = check_pixabay(
            env={"PIXABAY_API_KEY": "dummy"},
            fetch_json=fake_fetch,
        )
        self.assertEqual(state, "OK")
        self.assertIn("1 hasil sampel", detail)
        self.assertEqual(len(calls), 1)
        self.assertIn("q=parenting+family", calls[0][0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
