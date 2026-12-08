import os
import unittest
from unittest.mock import patch

from pipeline.langfuse_telemetry import record_llm_call


class FakeObservation:
    def __init__(self):
        self.updated = None

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def update(self, **kwargs):
        self.updated = kwargs


class FakeClient:
    def __init__(self):
        self.observation = FakeObservation()
        self.calls = []

    def start_as_current_observation(self, **kwargs):
        self.calls.append(kwargs)
        return self.observation


class LangfuseTelemetryTests(unittest.TestCase):
    def test_disabled_by_default(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertFalse(record_llm_call("gemini", 12, "success", client=FakeClient()))

    def test_metadata_only_payload(self):
        client = FakeClient()
        env = {
            "LANGFUSE_ENABLED": "true",
            "LANGFUSE_PUBLIC_KEY": "public-test",
            "LANGFUSE_SECRET_KEY": "secret-test",
        }
        with patch.dict(os.environ, env, clear=True):
            self.assertTrue(record_llm_call("gemini", 42, "success", client=client))

        self.assertEqual(client.calls, [{
            "as_type": "span",
            "name": "llm-provider-call",
        }])
        metadata = client.observation.updated["metadata"]
        self.assertEqual(metadata, {
            "provider": "gemini",
            "duration_ms": 42,
            "outcome": "success",
        })
        self.assertFalse(any("prompt" in key or "output" in key for key in metadata))

    def test_missing_credentials_is_noop(self):
        with patch.dict(os.environ, {"LANGFUSE_ENABLED": "true"}, clear=True):
            self.assertFalse(record_llm_call("groq", 1, "success", client=FakeClient()))

    def test_sdk_failure_is_nonfatal(self):
        class BrokenClient:
            def start_as_current_observation(self, **_kwargs):
                raise RuntimeError("do not forward this message")

        env = {
            "LANGFUSE_ENABLED": "true",
            "LANGFUSE_PUBLIC_KEY": "public-test",
            "LANGFUSE_SECRET_KEY": "secret-test",
        }
        with patch.dict(os.environ, env, clear=True):
            self.assertFalse(record_llm_call("groq", 1, "provider_error", "TimeoutError", client=BrokenClient()))


if __name__ == "__main__":
    unittest.main()
