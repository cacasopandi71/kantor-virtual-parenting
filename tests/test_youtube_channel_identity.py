"""Regresi identitas kanal YouTube untuk Publisher dan rekonsiliasi."""
import unittest

from pipeline.youtube import YouTubeNyata


class FakeRequest:
    def __init__(self, value):
        self.value = value

    def execute(self, num_retries=None):
        if isinstance(self.value, Exception):
            raise self.value
        return self.value


class FakeResource:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def list(self, **kwargs):
        self.calls.append(kwargs)
        return FakeRequest(self.response)


class YouTubeChannelIdentityTests(unittest.TestCase):
    def client(self, service):
        client = YouTubeNyata.__new__(YouTubeNyata)
        client.expected_channel_id = "UC_EXPECTED"
        client._channel_info = None
        client.s = service
        return client

    def test_selects_configured_channel_when_oauth_exposes_multiple(self):
        channels = FakeResource({
            "items": [
                {"id": "UC_OTHER", "contentDetails": {}},
                {
                    "id": "UC_EXPECTED",
                    "contentDetails": {
                        "relatedPlaylists": {"uploads": "uploads-expected"}
                    },
                },
            ]
        })

        class Service:
            def channels(self):
                return channels

        selected = self.client(Service())._verifikasi_kanal()
        self.assertEqual(selected["id"], "UC_EXPECTED")
        self.assertEqual(channels.calls[0]["maxResults"], 50)

    def test_fails_closed_when_expected_channel_is_not_available(self):
        channels = FakeResource({
            "items": [{"id": "UC_OTHER", "contentDetails": {}}]
        })

        class Service:
            def channels(self):
                return channels

        with self.assertRaisesRegex(RuntimeError, "tidak ditemukan secara unik"):
            self.client(Service())._verifikasi_kanal()

    def test_status_rejects_video_owned_by_another_channel(self):
        videos = FakeResource({
            "items": [{
                "snippet": {"channelId": "UC_OTHER"},
                "status": {
                    "privacyStatus": "public",
                    "uploadStatus": "processed",
                },
                "processingDetails": {"processingStatus": "succeeded"},
            }]
        })

        class Service:
            def videos(self):
                return videos

        client = self.client(Service())
        client._channel_info = {
            "id": "UC_EXPECTED",
            "contentDetails": {"relatedPlaylists": {"uploads": "uploads-expected"}},
        }

        with self.assertRaisesRegex(RuntimeError, "tidak dimiliki"):
            client.status("video-foreign")
        self.assertIn("snippet", videos.calls[0]["part"])


if __name__ == "__main__":
    unittest.main()
