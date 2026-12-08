"""Opt-in Langfuse telemetry with metadata-only payloads.

No prompts, completions, user identifiers, scripts, or exception messages are sent.
"""
import os
import re


def record_llm_call(provider, duration_ms, outcome, error_category=None, client=None):
    """Best-effort metadata-only event. Disabled unless explicitly enabled."""
    if os.getenv("LANGFUSE_ENABLED", "").strip().lower() != "true":
        return False
    if not os.getenv("LANGFUSE_PUBLIC_KEY") or not os.getenv("LANGFUSE_SECRET_KEY"):
        return False

    safe_provider = re.sub(r"[^A-Za-z0-9_.-]", "", str(provider))[:64] or "unknown"
    safe_outcome = outcome if outcome in {"success", "provider_error", "empty_output", "qa_rejected"} else "unknown"
    metadata = {
        "provider": safe_provider,
        "duration_ms": max(0, min(int(duration_ms), 86_400_000)),
        "outcome": safe_outcome,
    }
    if error_category:
        metadata["error_category"] = re.sub(
            r"[^A-Za-z0-9_.-]", "", str(error_category)
        )[:64]

    try:
        if client is None:
            from langfuse import get_client
            client = get_client()
        with client.start_as_current_observation(
            as_type="span",
            name="llm-provider-call",
        ) as observation:
            observation.update(
                metadata=metadata,
                level="ERROR" if safe_outcome == "provider_error" else "DEFAULT",
            )
        return True
    except Exception:
        # Observability must never break content production.
        return False
