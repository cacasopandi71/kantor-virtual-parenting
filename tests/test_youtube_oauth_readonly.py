import unittest

from tools.youtube_oauth_readonly import check


CHANNEL = "UCZ8gU7nvZiyQ_-tpIqVz_Lg"


class FakeYouTube:
    def __init__(self, client_id, client_secret, refresh_token, expected_channel_id):
        self.expected = expected_channel_id
        self.calls = 0

    def _verifikasi_kanal(self):
        self.calls += 1
        return {"id": self.expected}


class MismatchYouTube(FakeYouTube):
    def _verifikasi_kanal(self):
        self.calls += 1
        return {"id": "UC0000000000000000000000"}


class FailingYouTube(FakeYouTube):
    def _verifikasi_kanal(self):
        self.calls += 1
        raise RuntimeError("sensitive detail must not be printed")


class YouTubeOAuthReadOnlyTests(unittest.TestCase):
    def setUp(self):
        self.env = {
            "YT_CLIENT_ID": "test-client-id",
            "YT_CLIENT_SECRET": "test-client-secret",
            "YT_REFRESH_TOKEN": "test-refresh-token",
            "YT_EXPECTED_CHANNEL_ID": CHANNEL,
        }

    def test_matching_channel_passes(self):
        ok, detail = check(self.env, FakeYouTube)
        self.assertTrue(ok)
        self.assertEqual(detail, CHANNEL)

    def test_missing_secret_fails_without_client_creation(self):
        env = dict(self.env)
        del env["YT_REFRESH_TOKEN"]
        ok, detail = check(env, lambda *args: self.fail("client must not be created"))
        self.assertFalse(ok)
        self.assertIn("YT_REFRESH_TOKEN", detail)

    def test_invalid_channel_id_format_fails_before_oauth(self):
        env = dict(self.env, YT_EXPECTED_CHANNEL_ID="@AlbiruniStudio")
        ok, detail = check(env, lambda *args: self.fail("client must not be created"))
        self.assertFalse(ok)
        self.assertIn("format", detail)

    def test_channel_mismatch_fails_closed(self):
        ok, detail = check(self.env, MismatchYouTube)
        self.assertFalse(ok)
        self.assertIn("tidak cocok", detail)

    def test_api_error_does_not_expose_exception_message(self):
        ok, detail = check(self.env, FailingYouTube)
        self.assertFalse(ok)
        self.assertIn("RuntimeError", detail)
        self.assertNotIn("sensitive detail", detail)


if __name__ == "__main__":
    unittest.main(verbosity=2)
