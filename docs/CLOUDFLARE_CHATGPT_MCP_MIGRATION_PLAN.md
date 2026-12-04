# Cloudflare and ChatGPT Integration Migration Plan

Status: proposal only; no hosting migration or production changes authorized.

## Goals

- Keep GitHub as the source of truth for code, pull requests, reviews, and CI.
- Evaluate Cloudflare Workers as the first-choice target for a future staging environment.
- Keep the existing Vercel production project and canonical URL unchanged until a separate explicit production-migration approval.
- Add a dedicated Albiruni Studio MCP service for ChatGPT integration, isolated from the public website and CEO dashboard.
- Preserve current Google OAuth CEO access, privacy boundaries, public-office sanitization, Drive review, and YouTube publication safeguards.

## Repository facts confirmed during initial audit

- The root package is minimal and currently declares `@vercel/blob` as its only runtime dependency.
- `vercel.json` serves static assets from `public`, rewrites `/ceo` and `/login`, and includes private dashboard/status files in selected Vercel Functions.
- Current API handlers use the Vercel Node.js function contract (`handler(req, res)`), `process.env`, Node `fs/path/crypto`, and `@vercel/blob`.
- CEO Google OAuth callback uses Node crypto to verify Google JWKS signatures, PKCE, nonce, state, issuer, audience, and the CEO email allowlist.
- Public activity state currently uses private Vercel Blob with ETag-based optimistic concurrency and a bundled status fallback.
- Therefore, this is not a static-only hosting move. API runtime, auth, private file access, and storage must be deliberately adapted.

## Recommended target shape

### 1. Web delivery and API

Prefer a Cloudflare Worker with Static Assets / Workers Builds for the first new full-stack staging implementation. Cloudflare's current documentation recommends Workers for new Git-connected full-stack projects; Pages remains a valid static-hosting option, but we should not split the architecture prematurely.

- Static public assets: Worker Static Assets from `public/`.
- API: explicit Worker router (Hono or small native router) with route modules.
- Preview: isolated non-production Worker environment and separate secrets/storage.
- GitHub remains the review and CI authority. Disable automatic production deployment; deploy only from an approved workflow after staging checks.

### 2. API portability work

Do not copy Vercel handlers unchanged. Create a compatibility boundary and port routes in small increments:

- Replace `(req, res)` handlers with Fetch API `Request` / `Response`.
- Replace `process.env` with typed Worker `env` bindings.
- Replace Node-only crypto usage with Web Crypto after equivalence tests for HMAC, random values, and RSA/JWK verification.
- Replace `fs` reads of `private/*.html` and `private/status.json` with explicit Worker asset bindings or private object storage. Never expose private dashboard HTML or private status data as public static assets.
- Keep public projection as a strict whitelist; never expose titles, IDs, notes, URLs, provider quotas, identities, approval metadata, or credentials.
- Keep OAuth state, nonce, PKCE, cookie flags, issuer/audience/expiry checks, and CEO email allowlist. Revalidate Google token verification with known test vectors before staging use.

### 3. Storage strategy

Do not directly substitute a storage product without matching its concurrency and privacy guarantees.

- Public-office live activity: evaluate a Durable Object as the serialized, authoritative state coordinator. It should preserve monotonic timestamps and reject stale events; add bounded retries and tests for concurrent writes.
- Larger binary objects: evaluate private R2 buckets only if there is a demonstrated need. Video source files remain in Google Drive in this migration phase.
- CEO approval audit and content manifests: continue using the existing signed GitHub manifest workflow initially. Do not move approval authority into an unauthenticated MCP tool.
- Do not store OAuth tokens, signing secrets, or Drive/YouTube credentials in client-side assets or public KV.
- Keep Vercel Blob as the production store until the Cloudflare staging adapter passes parity and recovery tests.

### 4. Dedicated ChatGPT MCP service

Create a separate Worker service, for example `albiruni-mcp`, with its own deployment, environment, and security boundary. It must not be mixed into the public-office Worker or CEO dashboard bundle.

Initial read-only tools:
- `get_public_office_activity`: returns only the already-sanitized public projection.
- `get_system_health`: returns coarse service health, freshness, and safe component status.
- `get_workflow_summary`: returns aggregate workflow counts and safe stage states; no content identifiers or private URLs.

Later, only after separate security review:
- CEO-only operational tools may be considered behind explicit OAuth authorization, scoped permissions, audit logging, and confirmation for every consequential action.
- The MCP service must never expose a generic shell, arbitrary GitHub write, arbitrary Drive operation, raw environment values, or direct YouTube upload tool.
- It must not bypass the existing CEO approval signature, pair verification, checksum validation, channel validation, or Publisher workflow.
- No tool should be allowed to approve/publish content solely because a ChatGPT request asked it to.

ChatGPT Apps/MCP availability depends on the user's ChatGPT plan and workspace settings. Verify Developer Mode and custom app/connector availability in the actual account before building the final connection. The MCP endpoint must use authenticated access for private data; do not select unauthenticated access for CEO or operational tools.

### 5. Deployment and domain safety

- Keep `https://kantor-virtual-parenting.vercel.app/` as the canonical production URL during all evaluation.
- First create a separate Cloudflare staging hostname (for example, a workers.dev preview URL); do not modify production DNS or Vercel aliases.
- Use separate staging OAuth client/callback, secrets, storage namespace, and test fixtures. Never reuse production credentials in preview.
- Verify Google OAuth redirect URI registration and cookie SameSite/Secure behavior on the staging hostname.
- Use GitHub Actions with scoped Cloudflare API token only for the staging account/project. Do not enable push-to-production deployment.
- No Cloudflare production deploy, domain switch, Vercel shutdown, live Drive move, or YouTube publication is included in this plan.

## Incremental implementation gates

1. **Inventory and design (this PR):** document runtime dependencies, route inventory, data boundaries, and target architecture. No application code changes.
2. **Worker skeleton:** add an isolated Worker entrypoint and static asset configuration on a feature branch; verify local type/build/tests only.
3. **Read-only public API parity:** port public office projection and telemetry read path using test fixtures; no production secrets or writes.
4. **CEO authentication parity:** port OAuth and session handling with staging-only credentials and negative security tests.
5. **State/storage adapter:** implement Durable Object adapter and prove ordering, concurrency, stale-event handling, and recovery.
6. **MCP read-only prototype:** implement only the three read-only tools; test auth, privacy projection, and tool schemas.
7. **Staging integration:** deploy only after user supplies/authorizes Cloudflare staging setup; verify public site, 3D office, CEO login, telemetry, and MCP connector.
8. **Production migration proposal:** produce a separate risk/rollback plan and wait for explicit user approval. No automatic promotion.

## Acceptance criteria

- Existing Vercel production URL and behavior remain unchanged.
- All current tests continue to pass.
- Worker staging passes equivalent auth, CSRF, privacy, concurrency, and public projection tests.
- No secrets or private status data are present in static assets or MCP outputs.
- MCP tools are read-only in the initial release.
- GitHub PR checks and explicit deployment approval remain mandatory.
- No actual YouTube upload or Drive file move occurs during CI or migration testing.

## References

- Cloudflare Workers Builds: https://developers.cloudflare.com/workers/ci-cd/builds/
- Cloudflare Workers GitHub integration: https://developers.cloudflare.com/workers/ci-cd/builds/git-integration/github-integration/
- Cloudflare Pages Git integration: https://developers.cloudflare.com/pages/configuration/git-integration/
- Cloudflare ChatGPT App / MCP example: https://developers.cloudflare.com/workers/demos/chatgpt-app/
- Cloudflare MCP server: https://github.com/cloudflare/mcp
