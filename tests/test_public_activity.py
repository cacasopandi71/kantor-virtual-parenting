import json
import os
import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch

from pipeline.public_activity import kirim_aktivitas


class PublicActivityTelemetryTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {
            "PUBLIC_ACTIVITY_INGEST_URL": "https://example.invalid/event",
            "PUBLIC_ACTIVITY_INGEST_SECRET": "test-secret",
        })
        self.env.start()

    def tearDown(self):
        self.env.stop()

    def test_retries_transient_http_error_then_succeeds(self):
        class Response:
            status = 204
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False

        calls = []
        def send(request, timeout):
            calls.append(request)
            if len(calls) == 1:
                from urllib.error import HTTPError
                raise HTTPError(request.full_url, 503, "unavailable", {}, None)
            return Response()

        with patch("pipeline.public_activity.urlopen", side_effect=send), \
             patch("pipeline.public_activity.time.sleep"):
            self.assertTrue(kirim_aktivitas("pengisi_suara", "idle"))

        self.assertEqual(len(calls), 2)
        payload = json.loads(calls[-1].data.decode("utf-8"))
        self.assertEqual(set(payload), {"stage", "state", "at"})
        self.assertEqual(payload["stage"], "pengisi_suara")
        self.assertEqual(payload["state"], "idle")
        self.assertNotIn("test-secret", calls[-1].data.decode("utf-8"))

    def test_does_not_retry_permanent_client_error(self):
        from urllib.error import HTTPError
        def send(request, timeout):
            raise HTTPError(request.full_url, 400, "bad request", {}, None)

        with patch("pipeline.public_activity.urlopen", side_effect=send) as mocked, \
             patch("pipeline.public_activity.time.sleep"):
            self.assertFalse(kirim_aktivitas("editor", "idle"))
        self.assertEqual(mocked.call_count, 1)

    def test_missing_configuration_warns_without_network_or_secret_disclosure(self):
        cases = [
            ({"PUBLIC_ACTIVITY_INGEST_URL": "", "PUBLIC_ACTIVITY_INGEST_SECRET": "test-secret"}, "PUBLIC_ACTIVITY_INGEST_URL"),
            ({"PUBLIC_ACTIVITY_INGEST_URL": "https://example.invalid/event", "PUBLIC_ACTIVITY_INGEST_SECRET": ""}, "PUBLIC_ACTIVITY_INGEST_SECRET"),
            ({"PUBLIC_ACTIVITY_INGEST_URL": "", "PUBLIC_ACTIVITY_INGEST_SECRET": ""}, "PUBLIC_ACTIVITY_INGEST_URL, PUBLIC_ACTIVITY_INGEST_SECRET"),
        ]
        for values, expected in cases:
            with self.subTest(expected=expected):
                output = StringIO()
                with patch.dict(os.environ, values):
                    with patch("pipeline.public_activity.urlopen") as mocked:
                        with redirect_stdout(output):
                            self.assertFalse(kirim_aktivitas("editor", "working"))
                        mocked.assert_not_called()
                self.assertIn(expected, output.getvalue())
                self.assertNotIn("test-secret", output.getvalue())


if __name__ == "__main__":
    unittest.main()
