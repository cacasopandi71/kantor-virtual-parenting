"""Fail-closed tests for the configured YouTube channel identity."""
import unittest
from unittest.mock import MagicMock, patch

from pipeline.youtube import YouTubeNyata


class TestYouTubeChannelIdentity(unittest.TestCase):
    def setUp(self):
        self.service = MagicMock()
        self.channels = self.service.channels.return_value
        self.channel_list = self.channels.list.return_value
        self.channel_list.execute.return_value = {
            "items": [
                {
                    "id": "UC_TARGET_123",
                    "contentDetails": {
                        "relatedPlaylists": {"uploads": "UU_TARGET_123"}
                    },
                }
            ]
        }
        self.build_patcher = patch(
            "pipeline.youtube.build", return_value=self.service
        )
        self.build_patcher.start()
        self.addCleanup(self.build_patcher.stop)

    def make_client(self, expected="UC_TARGET_123"):
        return YouTubeNyata("client-id", "client-secret", "refresh-token", expected)

    def test_expected_channel_id_is_required(self):
        with self.assertRaisesRegex(ValueError, "YT_EXPECTED_CHANNEL_ID"):
            self.make_client(expected="")

    def test_matching_channel_is_accepted(self):
        client = self.make_client()
        info = client._verifikasi_kanal()
        self.assertEqual(info["id"], "UC_TARGET_123")
        self.channel_list.execute.assert_called_once()

    def test_mismatched_channel_is_rejected(self):
        client = self.make_client(expected="UC_DIFFERENT_456")
        with self.assertRaisesRegex(RuntimeError, "tidak cocok"):
            client._verifikasi_kanal()

    def test_multiple_channels_are_rejected(self):
        self.channel_list.execute.return_value = {
            "items": [
                {"id": "UC_TARGET_123"},
                {"id": "UC_ANOTHER_456"},
            ]
        }
        client = self.make_client()
        with self.assertRaisesRegex(RuntimeError, "tidak tunggal"):
            client._verifikasi_kanal()

    def test_upload_is_blocked_before_video_insert_on_channel_mismatch(self):
        client = self.make_client(expected="UC_DIFFERENT_456")
        with self.assertRaisesRegex(RuntimeError, "tidak cocok"):
            client.unggah("synthetic.mp4", "Synthetic", "Synthetic test")
        self.service.videos.assert_not_called()

    def test_channel_identity_is_cached_after_successful_verification(self):
        client = self.make_client()
        client._verifikasi_kanal()
        client._verifikasi_kanal()
        self.channel_list.execute.assert_called_once()

    def test_upload_always_requests_private_visibility(self):
        client = self.make_client()
        request = MagicMock()
        request.next_chunk.return_value = (None, {"id": "video-private"})
        self.service.videos.return_value.insert.return_value = request

        with patch("googleapiclient.http.MediaFileUpload"):
            video_id = client.unggah("synthetic.mp4", "Synthetic", "Synthetic test")

        self.assertEqual(video_id, "video-private")
        body = self.service.videos.return_value.insert.call_args.kwargs["body"]
        self.assertEqual(body["status"]["privacyStatus"], "private")


if __name__ == "__main__":
    unittest.main()
