"""Tes diagnostik OAuth YouTube yang tidak membocorkan kredensial."""

import unittest

from google.auth.exceptions import RefreshError

from pipeline.youtube import (
    YouTubeOAuthRefreshError,
    _oauth_error_code,
)


class YouTubeOAuthDiagnosticsTest(unittest.TestCase):
    def test_extract_invalid_grant_from_google_response(self):
        exc = RefreshError("token refresh failed", {"error": "invalid_grant"})
        self.assertEqual(_oauth_error_code(exc), "invalid_grant")

    def test_extract_invalid_client_from_message(self):
        exc = RefreshError("invalid_client: OAuth client rejected")
        self.assertEqual(_oauth_error_code(exc), "invalid_client")

    def test_unknown_error_is_allowlisted(self):
        exc = RefreshError("private response content and secret-like text")
        self.assertEqual(_oauth_error_code(exc), "unknown")

    def test_diagnostic_never_echoes_raw_response(self):
        exc = RefreshError(
            "raw response must not appear",
            {"error": "invalid_grant", "error_description": "sensitive response"},
        )
        diagnostic = YouTubeOAuthRefreshError(_oauth_error_code(exc))
        self.assertEqual(diagnostic.code, "invalid_grant")
        self.assertNotIn("sensitive response", str(diagnostic))
        self.assertNotIn("raw response", str(diagnostic))

    def test_unknown_code_is_normalized(self):
        diagnostic = YouTubeOAuthRefreshError("unrecognized_private_value")
        self.assertEqual(diagnostic.code, "unknown")
        self.assertNotIn("unrecognized_private_value", str(diagnostic))


if __name__ == "__main__":
    unittest.main()
