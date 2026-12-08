"""Live non-production smoke test for Gemini -> Groq -> OpenRouter Free.

Only synthetic prompts are sent. No family data, Drive, or YouTube is involved.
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
TRANSIENT_HTTP_STATUSES = (408, 425, 429, 500, 502, 503, 504)


def is_transient_timeout(exc):
    pending, seen = [exc], set()
    while pending:
        current = pending.pop()
        if id(current) in seen:
            continue
        seen.add(id(current))
        if isinstance(current, (TimeoutError, socket.timeout)):
            return True
        for nested in (getattr(current, "reason", None), getattr(current, "__cause__", None),
                       getattr(current, "__context__", None)):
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
        for attempt in range(3):
            try:
                return provider(system, prompt)
            except Exception as exc:
                status = getattr(exc, "code", None) or getattr(exc, "status_code", None)
                transient_timeout = is_transient_timeout(exc)
                if timeout_state is not None and attempt == 2:
                    timeout_state[0] = transient_timeout
                if (status in TRANSIENT_HTTP_STATUSES or transient_timeout) and attempt < 2:
                    reason = f"HTTP {status}" if status else type(exc).__name__
                    print(f"{name} transient {reason}; retry {attempt + 1}/2")
                    time.sleep(3 * (attempt + 1))
                    continue
                print(f"{name} diagnostic: {type(exc).__name__}: {_detail_error(exc)}")
                raise
        raise RuntimeError(f"{name} retries exhausted")
    return call


def run_case(label, chain, expected_provider, token):
    with tempfile.TemporaryDirectory(prefix="kvp-llm-smoke-") as cache:
        router = Router(chain, cache)
        result, selected = router.tanya(
            prompt=f"Return exactly this test token and nothing else: {token}",
            sistem=SYSTEM,
            valid=lambda value: isinstance(value, str) and bool(value.strip()),
        )
        if selected != expected_provider:
            raise RuntimeError(f"{label}: expected {expected_provider}, selected {selected}")
        if not isinstance(result, str) or not result.strip():
            raise RuntimeError(f"{label}: provider returned empty text")
        print(f"{label}: PASS (selected {selected}; synthetic response)")


def run_gemini_primary(provider):
    timeout_state = [False]
    try:
        run_case(
            "Scenario 1 / Gemini primary",
            [("gemini", traced_provider("Gemini", provider, timeout_state))],
            "gemini",
            "KVP-SMOKE-GEMINI-PRIMARY-OK",
        )
        return False
    except RouterError as exc:
        statuses = {int(v) for v in re.findall(r"HTTP (408|425|429|500|502|503|504)", str(exc))}
        if not statuses and not timeout_state[0]:
            raise
        reasons = [f"HTTP {v}" for v in sorted(statuses)]
        if timeout_state[0]:
            reasons.append("network timeout")
        print(
            "Scenario 1 / Gemini primary: DEGRADED "
            f"({', '.join(reasons)} after bounded retries; fallback scenarios continue)"
        )
        return True


def main():
    for secret in ("GEMINI_API_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY"):
        require_secret(secret)

    providers = dict(bangun_rantai())
    expected = ("gemini", "groq", "openrouter")
    actual = tuple(name for name in expected if name in providers)
    if actual != expected:
        raise RuntimeError(f"Configured provider chain is incomplete or misordered: {actual}")

    gemini_degraded = run_gemini_primary(providers["gemini"])

    # Simulate Gemini outage locally and verify Groq takes over.
    run_case(
        "Scenario 2 / Groq first fallback",
        [("gemini", force_failure), ("groq", providers["groq"])],
        "groq",
        "KVP-SMOKE-GROQ-FALLBACK-OK",
    )

    # Simulate both preferred providers failing and verify OpenRouter Free.
    run_case(
        "Scenario 3 / OpenRouter second fallback",
        [("gemini", force_failure), ("groq", force_failure),
         ("openrouter", providers["openrouter"])],
        "openrouter",
        "KVP-SMOKE-OPENROUTER-FALLBACK-OK",
    )

    if gemini_degraded:
        print("LLM fallback smoke test: DEGRADED (Gemini temporary outage; Groq and OpenRouter passed).")
    else:
        print("LLM fallback smoke test: ALL THREE SCENARIOS PASSED")
    print("Only synthetic text was sent; no production content was created.")


if __name__ == "__main__":
    main()
