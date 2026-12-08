import tempfile
import unittest
from unittest.mock import patch

from pipeline.llm_router import Router, RouterError


class RouterLangfuseIntegrationTests(unittest.TestCase):
    def test_success_records_provider_and_latency_without_payload(self):
        with tempfile.TemporaryDirectory() as cache:
            with patch("pipeline.llm_router.record_llm_call") as record:
                result = Router([("gemini", lambda _system, _prompt: "safe script")], cache).tanya(
                    "private prompt", "private system"
                )
        self.assertEqual(result, ("safe script", "gemini"))
        record.assert_called_once()
        args, _kwargs = record.call_args
        self.assertEqual(args[0], "gemini")
        self.assertGreaterEqual(args[1], 0)
        self.assertEqual(args[2], "success")
        self.assertEqual(len(args), 3)

    def test_provider_error_records_only_exception_class_and_fails_over(self):
        def fail(_system, _prompt):
            raise TimeoutError("sensitive provider response")

        with tempfile.TemporaryDirectory() as cache:
            with patch("pipeline.llm_router.record_llm_call") as record:
                result = Router([
                    ("gemini", fail),
                    ("groq", lambda _system, _prompt: "fallback script"),
                ], cache).tanya("private prompt")

        self.assertEqual(result, ("fallback script", "groq"))
        self.assertEqual(record.call_count, 2)
        self.assertEqual(record.call_args_list[0].args[2:], ("provider_error", "TimeoutError"))
        self.assertEqual(record.call_args_list[1].args[2:], ("success",))

    def test_qa_rejection_records_outcome_and_continues(self):
        with tempfile.TemporaryDirectory() as cache:
            with patch("pipeline.llm_router.record_llm_call") as record:
                result = Router([
                    ("gemini", lambda _system, _prompt: "rejected"),
                    ("groq", lambda _system, _prompt: "accepted"),
                ], cache).tanya("private prompt", valid=lambda text: text == "accepted")

        self.assertEqual(result, ("accepted", "groq"))
        self.assertEqual(record.call_args_list[0].args[2:], ("qa_rejected",))


if __name__ == "__main__":
    unittest.main()
