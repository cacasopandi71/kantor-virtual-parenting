import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from pipeline.llm_router import Router, RouterError


def http_error(status, headers=None):
    return HTTPError("https://provider.invalid", status, "temporary", headers or {}, None)


def ask(chain, **kwargs):
    with tempfile.TemporaryDirectory(prefix="kvp-router-test-") as cache:
        return Router(chain, cache, **kwargs).tanya("synthetic prompt")


class LLMRouterRetryTests(unittest.TestCase):
    def test_retries_groq_rate_limit_then_returns_primary(self):
        calls = []
        def groq(_system, _prompt):
            calls.append("groq")
            if len(calls) == 1:
                raise http_error(429)
            return "valid synthetic result"
        with patch("pipeline.llm_router.time.sleep") as sleep:
            result = ask([("groq", groq)], retry_base_seconds=0)
        self.assertEqual(result, ("valid synthetic result", "groq"))
        self.assertEqual(calls, ["groq", "groq"])
        sleep.assert_called_once()

    def test_retries_gemini_503_then_uses_it(self):
        calls = []
        def gemini(_system, _prompt):
            calls.append(1)
            if len(calls) < 3:
                raise http_error(503)
            return "gemini synthetic result"
        with patch("pipeline.llm_router.time.sleep"):
            result = ask([("gemini", gemini)], retry_base_seconds=0)
        self.assertEqual(result[1], "gemini")
        self.assertEqual(len(calls), 3)

    def test_exhausted_transient_provider_falls_back_to_next_provider(self):
        calls = []
        def groq(_system, _prompt):
            calls.append("groq")
            raise http_error(429)
        def gemini(_system, _prompt):
            calls.append("gemini")
            return "fallback result"
        with patch("pipeline.llm_router.time.sleep"):
            result = ask([("groq", groq), ("gemini", gemini)], retry_base_seconds=0)
        self.assertEqual(result, ("fallback result", "gemini"))
        self.assertEqual(calls, ["groq", "groq", "groq", "gemini"])

    def test_honors_retry_after_header_with_cap(self):
        calls = []
        def provider(_system, _prompt):
            calls.append(1)
            if len(calls) == 1:
                raise http_error(429, {"Retry-After": "2"})
            return "ok"
        with patch("pipeline.llm_router.time.sleep") as sleep:
            ask([("provider", provider)])
        sleep.assert_called_once_with(2.0)

    def test_does_not_retry_auth_or_other_permanent_errors(self):
        calls = []
        def provider(_system, _prompt):
            calls.append(1)
            raise http_error(401)
        with patch("pipeline.llm_router.time.sleep") as sleep:
            with self.assertRaises(RouterError):
                ask([("provider", provider)])
        self.assertEqual(len(calls), 1)
        sleep.assert_not_called()


if __name__ == "__main__":
    unittest.main()
