import json
import os
import unittest
from io import BytesIO
from unittest.mock import patch

from pipeline.providers import bangun_rantai, openai_compat


class ProviderTests(unittest.TestCase):
    def test_gemini_is_primary_and_openrouter_is_last_fallback(self):
        cfg = {
            "rantai_llm": ["gemini", "groq", "openrouter"],
            "penyedia": {
                name: {
                    "base_url": "https://example.test/v1",
                    "kunci_env": name.upper() + "_API_KEY",
                    "model": model,
                }
                for name, model in (
                    ("groq", "g-model"),
                    ("gemini", "g-model"),
                    ("openrouter", "openrouter/free"),
                )
            },
        }
        chain = bangun_rantai(cfg)
        self.assertEqual([name for name, _ in chain], ["gemini", "groq", "openrouter"])

    def test_openrouter_rejects_paid_model_before_network(self):
        with self.assertRaisesRegex(ValueError, "hanya diizinkan memakai model gratis"):
            openai_compat(
                "https://openrouter.ai/api/v1",
                "OPENROUTER_API_KEY",
                "openai/gpt-4o",
                provider_name="openrouter",
            )

    def test_openrouter_accepts_free_alias(self):
        provider = openai_compat(
            "https://openrouter.ai/api/v1",
            "OPENROUTER_API_KEY",
            "openrouter/free",
            provider_name="openrouter",
        )
        self.assertTrue(callable(provider))

    def test_openrouter_request_uses_free_alias_and_identification_headers(self):
        payload = {
            "choices": [{"message": {"content": "hasil sintetis"}}]
        }
        captured = {}

        class FakeResponse(BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *args):
                self.close()

        def fake_urlopen(request, timeout):
            captured["url"] = request.full_url
            captured["body"] = json.loads(request.data.decode("utf-8"))
            captured["headers"] = request.headers
            captured["timeout"] = timeout
            return FakeResponse(json.dumps(payload).encode("utf-8"))

        provider = openai_compat(
            "https://openrouter.ai/api/v1",
            "OPENROUTER_API_KEY",
            "openrouter/free",
            provider_name="openrouter",
        )
        with patch.dict(os.environ, {"OPENROUTER_API_KEY": "test-secret"}):
            with patch("pipeline.providers.urllib.request.urlopen", side_effect=fake_urlopen):
                result = provider("system", "prompt")

        self.assertEqual(result, "hasil sintetis")
        self.assertEqual(captured["url"], "https://openrouter.ai/api/v1/chat/completions")
        self.assertEqual(captured["body"]["model"], "openrouter/free")
        self.assertEqual(captured["headers"]["Authorization"], "Bearer test-secret")
        self.assertEqual(captured["headers"]["Http-referer"], "https://kantor-virtual-parenting.vercel.app")
        self.assertEqual(captured["headers"]["X-title"], "Kantor Virtual Parenting")

    def test_openrouter_missing_key_fails_without_network(self):
        provider = openai_compat(
            "https://openrouter.ai/api/v1",
            "OPENROUTER_API_KEY",
            "openrouter/free",
            provider_name="openrouter",
        )
        with patch.dict(os.environ, {}, clear=True):
            with patch("pipeline.providers.urllib.request.urlopen") as network:
                with self.assertRaisesRegex(RuntimeError, "OPENROUTER_API_KEY belum diisi"):
                    provider("system", "prompt")
                network.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
