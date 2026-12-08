# Langfuse metadata-only observability (opt-in)

This adapter records provider-call operational metadata only. It is intentionally
disabled by default and does not alter QA, retry, provider order, Drive handoff,
YouTube approval, or deployment behavior.

## Data boundary

Allowed fields: provider label, elapsed milliseconds, outcome category, and
exception class name only. The adapter never supplies prompts, completions,
scripts, topic text, user IDs, child/family information, API responses, or raw
exception messages to Langfuse.

Telemetry is best-effort: missing credentials, missing SDK, or Langfuse errors
must not interrupt provider failover or production.

## Enablement (separate approval required)

1. Create a Langfuse project and review its retention, region, access, and billing settings.
2. Install the optional dependency from `requirements-observability.txt`.
3. Configure `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, and optionally
   `LANGFUSE_BASE_URL` in the runtime's secret manager.
4. Set `LANGFUSE_ENABLED=true` only after explicit approval.

No workflow or production secret is modified by this PR. Keep the flag unset or
false until the account, retention, access controls, and costs are reviewed.
For Python SDK v5, use Langfuse Cloud or self-hosted Langfuse 4.59.0+.

## Local tests

```bash
python -m unittest discover -s tests -p 'test_*langfuse*.py'
```

Tests use a fake client and do not make network requests.
