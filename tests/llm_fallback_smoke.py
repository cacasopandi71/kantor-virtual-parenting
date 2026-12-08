"""Live but non-production smoke test for the configured LLM fallback chain.

Only synthetic prompts are sent. No child/family data, files, Drive, or YouTube
are involved. Provider response text is never printed or persisted beyond a
temporary cache directory that is automatically removed.
"""
import re
import socket
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline.llm_router import Router, RouterError, _detail_error
from pipeline.providers import bangun_rantai


SYSTEM = (
    "You are performing a technical connectivity test. "
    "Reply with exactly the short token requested by the user, with no explanation."
)

TRANSIENT_HTTP_STATUSES = (429, 500, 502, 503, 504)


def is_transient_timeout(exc):
    """Detect direct and urllib-wrapped socket timeouts without masking other errors."""
    pending = [exc]
    seen = set()
    while pending:
        current = pending.pop()
        if id(current) in seen:
            continue
        seen.add(id(current))
        if isinstance(current, (TimeoutError, socket.timeout)):
            return True
        for nested in (
            getattr(current, "reason", None),
            getattr(current, "__cause__", None),
            getattr(current, "__context__", None),
        ):
            if isinstance(nested, BaseException):
                pending.append(nested)
    return False


def require_secret(name):
    import os
    if not os.environ.get(name, "").strip():
        raise RuntimeError(f"Required smoke-test secret is missing: {name}")


def force_failure(_system, _prompt):
    raise RuntimeError("synthetic forced provider failure for fallback verification")


def traced_provider(name, provider, timeout_state=None):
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
                # urllib.error.URLError commonly wraps socket timeouts in .reason.
                transient_timeout = is_transient_timeout(exc)
                # Classify only the terminal provider failure. An earlier timeout
                # followed by an auth/config error must remain a hard failure.
                if timeout_state is not None and attempt == 2:
                    timeout_state[0] = transient_timeout
                if (status in TRANSIENT_HTTP_STATUSES or transient_timeout) and attempt < 2:
                    reason = f"HTTP {status}" if status else type(exc).__name__
                    print(f"{name} transient {reason}; retry {attempt + 1}/2")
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


def run_gemini_case(provider):
    # Gemini is isolated: no OpenRouter request is made from this scenario.
    # Preserve the actual exception classification; RouterError intentionally
    # stores sanitized strings and must not be parsed to infer timeout types.
    timeout_state = [False]
    try:
        run_case(
            "Scenario 2 / first fallback",
            [
                ("groq", force_failure),
                ("gemini", traced_provider("Gemini", provider, timeout_state)),
            ],
            "gemini",
            "KVP-SMOKE-GEMINI-OK",
        )
        return False
    except RouterError as exc:
        # A temporary Gemini capacity/rate-limit issue should not prevent the
        # independent OpenRouter smoke test. Authentication/configuration and
        # other non-transient failures remain hard failures.
        statuses = {
            int(value)
            for value in re.findall(r"HTTP (429|500|502|503|504)", str(exc))
        }
        transient_timeout = timeout_state[0]
        if not statuses and not transient_timeout:
            raise
        reasons = [f"HTTP {value}" for value in sorted(statuses)]
        if transient_timeout:
            reasons.append("network timeout")
        reason_text = " and ".join(reasons)
        print(
            "Scenario 2 / first fallback: DEGRADED "
            f"(Gemini temporary {reason_text} after bounded retries; "
            "continuing to verify OpenRouter independently)"
        )
        return True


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

    # Case 2: Simulate a Groq outage locally; test Gemini. A transient Gemini
    # outage is reported as DEGRADED, then the independent OpenRouter test runs.
    gemini_degraded = run_gemini_case(providers["gemini"])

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

    if gemini_degraded:
        print("LLM fallback smoke test: DEGRADED (Groq and OpenRouter passed; Gemini temporarily unavailable).")
    else:
        print("LLM fallback smoke test: ALL THREE SCENARIOS PASSED")
    print("Only synthetic text was sent; no production content was created.")


if __name__ == "__main__":
    main()
