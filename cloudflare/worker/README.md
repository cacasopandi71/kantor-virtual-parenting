# Albiruni Studio — Cloudflare staging scaffold

This directory contains an isolated Cloudflare Workers entrypoint. It is not connected to a Cloudflare account and has not been deployed.

## Current scope

- Serves the existing `public/` directory through Workers Static Assets.
- Routes `/api/*` through the Worker first.
- Exposes only `GET /api/cloudflare/health`, a non-sensitive scaffold health response.
- Returns `404 ROUTE_NOT_MIGRATED` for every other API route. This is intentional: Vercel handlers are not silently proxied, exposed as assets, or treated as Cloudflare-compatible.
- Has no secrets, OAuth credentials, storage bindings, custom domains, or production routes.

## Local tests

From the repository root:

```sh
node --test tests/test_cloudflare_worker.mjs
```

## Local preview (optional, after installing Wrangler)

Run from the repository root:

```sh
npx wrangler dev --config cloudflare/worker/wrangler.jsonc
```

The configured static asset directory is the existing repository `public/` folder. The private `private/` directory is deliberately outside the asset directory.

## Cloudflare dashboard setup — not performed

When the owner is ready to create a staging Worker:

1. Create a separate Worker named exactly `albiruni-studio-staging`.
2. Connect only this GitHub repository.
3. Set the config path to `cloudflare/worker/wrangler.jsonc`.
4. Keep deployments limited to the feature branch or a dedicated staging branch; do not connect `main` as an automatic production deployment.
5. Review preview behavior before enabling any staging deployment.
6. Do not add production secrets or configure a custom production domain.

Workers Builds can create preview deployments for pull requests when configured to run Wrangler preview. The dashboard connection and any first deployment require explicit owner action.

## Next implementation gates

1. Validate this scaffold with the repository's CI and Wrangler configuration validation.
2. Add static route parity tests for public pages and verify no private files enter the asset manifest.
3. Port only the public-office read projection using fixtures and Worker-native APIs.
4. Port CEO authentication separately with staging-only OAuth credentials and security tests.
5. Evaluate Durable Objects for ordered activity writes; do not replace Vercel Blob until concurrency and recovery parity is proven.
6. Implement the read-only MCP service as a separate Worker only after public projection and access boundaries are validated.

No production migration, DNS change, Vercel configuration change, Drive operation, or YouTube publication is part of this scaffold.
