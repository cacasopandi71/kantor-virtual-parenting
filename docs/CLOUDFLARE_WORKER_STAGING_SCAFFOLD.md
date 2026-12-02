# Cloudflare Worker staging scaffold

## Decision

The first implementation is a deliberately small Cloudflare Worker with Static Assets, not a full API migration. It is isolated from the existing Vercel runtime and uses the existing `public/` directory only.

## Route contract

| Request | Behavior |
|---|---|
| `GET /api/cloudflare/health` | Returns non-sensitive scaffold health metadata |
| Other `/api/*` | Returns `404 ROUTE_NOT_MIGRATED` |
| Non-API paths | Delegated to Workers Static Assets |

This prevents unported Vercel endpoints from being mistaken for working Worker routes.

## Privacy boundary

- Asset root is `public/` only.
- The private dashboard and private status source remain outside the asset root.
- No production environment variables or secrets are referenced.
- No OAuth, Blob, Drive, YouTube, or approval endpoints have been ported.
- Health output contains no account, employee, content, workflow, or credential data.

## Validation

Run:

```sh
node --test tests/test_cloudflare_worker.mjs
```

Wrangler preview command:

```sh
npx wrangler dev --config cloudflare/worker/wrangler.jsonc
```

## Deployment boundary

No Cloudflare account was connected, no Worker was deployed, and no DNS/domain configuration was changed. The first staging deployment requires the owner's Cloudflare dashboard action and a separate review of build/preview branch settings.

## Documentation

- [Workers Static Assets](https://developers.cloudflare.com/workers/static-assets/)
- [Workers Builds](https://developers.cloudflare.com/workers/ci-cd/builds/)
- [GitHub integration](https://developers.cloudflare.com/workers/ci-cd/builds/git-integration/github-integration/)
