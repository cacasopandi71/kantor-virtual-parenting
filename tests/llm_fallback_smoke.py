"""Live but non-production smoke test for the configured LLM fallback chain.

Only synthetic prompts are sent. No child/family data, files, Drive, or YouTube
are involved. Provider response text is never printed or persisted beyond a
temporary cache directory that is automatically removed.
"""
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline.llm_router import Router, _detail_error
from pipeline.providers import bangun_rantai


SYSTEM = (
    "You are performing a technical connectivity test. "
    "Reply with exactly the short token requested by the user, with no explanation."
)


def require_secret(name):
    import os
    if not os.environ.get(name, "").strip():
        raise RuntimeError(f"Required smoke-test secret is missing: {name}")


def force_failure(_system, _prompt):
    raise RuntimeError("synthetic forced provider failure for fallback verification")


def traced_provider(name, provider):
    def call(system, prompt):
        # Temporary provider overload/rate limits should not immediately mark a
        # configured fallback as broken. Retry only transient HTTP statuses.
        for attempt in range(3):
            try:
                return provider(system, prompt)
            except Exception as exc:
                status = (
                    getattr(exc, "code", None)
                    or getattr(exc, "status_code", None)
                )
                if status in (429, 500, 502, 503, 504) and attempt < 2:
                    print(f"{name} transient HTTP {status}; retry {attempt + 1}/2")
                    time.sleep(3 * (attempt + 1))
                    continue
                # Print only sanitized provider diagnostics; never print response text or credentials.
                print(f"{name} attempt diagnostic: {type(exc).__name__}: {_detail_error(exc)}")
                raise
        raise RuntimeError(f"{name} retries exhausted")
    return call


def run_case(label, chain, expected_provider, token):
    with tempfile.TemporaryDirectory(prefix="kvp-llm-smoke-") as cache:
        router = Router(chain, cache)
        text, selected = router.tanya(
            prompt=f"Return exactly this test token and nothing else: {token}",
            sistem=SYSTEM,
            valid=lambda value: isinstance(value, str) and bool(value.strip()),
        )
        if selected != expected_provider:
            raise RuntimeError(
                f"{label}: expected provider {expected_provider}, selected {selected}"
            )
        if not isinstance(text, str) or not text.strip():
            raise RuntimeError(f"{label}: provider returned empty text")
        print(f"{label}: PASS (selected {selected}; non-empty response)")


def main():
    for secret in ("GROQ_API_KEY", "GEMINI_API_KEY", "OPENROUTER_API_KEY"):
        require_secret(secret)

    providers = dict(bangun_rantai())
    expected = ("groq", "gemini", "openrouter")
    if tuple(name for name in ("groq", "gemini", "openrouter") if name in providers) != expected:
        raise RuntimeError("Configured provider chain is incomplete")

    # Case 1: Groq responds successfully as primary.
    run_case(
        "Scenario 1 / primary",
        [("groq", providers["groq"])],
        "groq",
        "KVP-SMOKE-GROQ-OK",
    )

    # Case 2: Simulate a Groq outage locally; Gemini must answer.
    run_case(
        "Scenario 2 / first fallback",
        [
            ("groq", force_failure),
            ("gemini", traced_provider("Gemini", providers["gemini"])),
        ],
        "gemini",
        "KVP-SMOKE-GEMINI-OK",
    )

    # Case 3: Simulate Groq and Gemini outages locally; OpenRouter Free must answer.
    run_case(
        "Scenario 3 / second fallback",
        [
            ("groq", force_failure),
            ("gemini", force_failure),
            ("openrouter", providers["openrouter"]),
        ],
        "openrouter",
        "KVP-SMOKE-OPENROUTER-OK",
    )

    print("LLM fallback smoke test: ALL THREE SCENARIOS PASSED")
    print("Only synthetic text was sent; no production content was created.")


if __name__ == "__main__":
    main()
