# Albiruni Studio — Cloudflare staging scaffold

This isolated Worker serves the existing public directory and only explicitly ported API routes. It is not connected to a Cloudflare account and has not been deployed.

## Implemented routes

- `GET /api/cloudflare/health`: non-sensitive scaffold health metadata.
- `GET /api/public-office`: sanitized public activity projection.
- Other `/api/*`: `404 ROUTE_NOT_MIGRATED`, fail closed.
- Non-API requests: delegated to Workers Static Assets.

All JSON API responses include `X-Robots-Tag: noindex, nofollow`, `Cache-Control: no-store`, and anti-sniff/frame/referrer headers.

## Public activity data binding

The public-office endpoint reads `live-state.json` from a Cloudflare KV namespace bound as `PUBLIC_OFFICE_STATE`. The binding is intentionally absent from the Wrangler config. Until an isolated staging namespace is created and seeded with synthetic data, the endpoint returns 503. It does not proxy or read production Vercel Blob data.

The response is an explicit whitelist. It omits titles, content IDs, notes, URLs, employee identities, credentials, approval metadata, and provider/quota details. Stale data is labelled stale; unavailable data is never presented as live.

Projection logic supports both Vercel's schema v2 (legacy video-derived activity) and schema v3 (agent-derived activity), with regression tests for both. Cloudflare additionally rejects an array where the schema requires an `agents` object; this is deliberate input hardening.

## Synthetic fixture

`fixtures/public-office-synthetic-v3.json` is fictional test data only. It contains role-level states and no real employees, content IDs, titles, URLs, credentials, or operational metadata. It is not wired into the Worker, CI deployment, Vercel, or any production workflow.

The fixture timestamp is intentionally a fixed example. For a local freshness demonstration, update `updated_at` to a current UTC timestamp before loading it into a manually configured local-only KV binding. Do not copy this fixture into production or any production-connected namespace. No automated seeding command is provided.

## Local tests

```sh
node --test tests/test_cloudflare_worker.mjs
```

## Preview (not deployed)

```sh
npx wrangler dev --config cloudflare/worker/wrangler.jsonc
```

The static asset directory is `public/` only; `private/` remains outside it. No Cloudflare account, KV namespace, secret, deployment, custom domain, or DNS change has been configured.

## Next gates

1. Validate Wrangler configuration and static asset manifest.
2. After owner approval, create an isolated staging KV namespace and seed synthetic fixtures only.
3. Port CEO authentication separately with staging-only OAuth credentials.
4. Evaluate Durable Objects for ordered telemetry writes; do not replace Vercel Blob until concurrency and recovery parity is proven.
5. Implement read-only MCP as a separate Worker after the public projection boundary is validated.
