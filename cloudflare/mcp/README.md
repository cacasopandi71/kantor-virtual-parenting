# Albiruni Studio — Read-only MCP Worker

This is a separate MCP Worker for ChatGPT and other MCP clients. It is intentionally isolated from the public website Worker and from CEO approval, Google Drive, and YouTube publishing paths.

## Endpoint contract

- `POST /mcp`: stateless MCP endpoint.
- `GET /health`: non-sensitive scaffold metadata.
- Other paths: 404.
- Three read-only tools:
  - `get_public_office_activity`
  - `get_system_health`
  - `get_workflow_summary`

All three tools read only `PUBLIC_OFFICE_STATE` key `live-state.json` and reuse the public-office sanitizer from the staging Worker. They never call GitHub, Vercel, Google Drive, YouTube, or private application APIs.

## Security boundary

- No write, approval, deployment, file movement, publishing, or arbitrary API tools exist.
- No user input is accepted by the tools.
- No content IDs, titles, filenames, URLs, employee identities, prompts, approval metadata, credentials, or provider/quota data are returned.
- Health reports only public telemetry availability/freshness; it is not an infrastructure-wide health check.
- The MCP endpoint is unauthenticated in this first phase because its only data source is the explicitly sanitized public projection. Do not add private data to this Worker. If private CEO-only tools are ever required, add OAuth and explicit scopes before exposing them.
- The Worker has no KV binding in its config. It returns an unavailable result until an isolated staging KV namespace is explicitly provisioned and bound. No production data is read or copied.

## Local validation

From the repository root:

```sh
npm install --prefix cloudflare/mcp
node --test cloudflare/mcp/tests/tools.test.mjs
npx --yes wrangler@4.169.1 deploy --dry-run --outdir /tmp/albiruni-mcp-dry-run --config cloudflare/mcp/wrangler.jsonc
```

Local preview:

```sh
npm run --prefix cloudflare/mcp dev
```

Connect an MCP Inspector to `http://localhost:8787/mcp`. Do not deploy from this local preview.

## Staging gates

1. Merge the prerequisite public-office Worker PR only after owner approval.
2. Create a separate staging KV namespace after explicit owner approval; bind it as `PUBLIC_OFFICE_STATE` in this Worker and seed synthetic data only.
3. Run MCP Inspector tests and privacy checks against synthetic data.
4. Deploy to a dedicated `workers.dev` staging endpoint only after explicit owner approval.
5. Do not connect production telemetry, add private tools, change DNS, or deploy production without separate approval.


## Pull request validation

The safe-regression workflow also validates this stacked PR against its prerequisite Cloudflare staging branch. CI performs dependency installation and a Wrangler dry-run only; it does not deploy.
