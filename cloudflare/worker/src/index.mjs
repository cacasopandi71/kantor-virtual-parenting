const JSON_HEADERS = {
  "Content-Type": "application/json; charset=utf-8",
  "Cache-Control": "no-store, max-age=0",
  "X-Content-Type-Options": "nosniff",
  "X-Frame-Options": "DENY",
  "Referrer-Policy": "no-referrer"
};

function json(payload, status = 200) {
  return new Response(JSON.stringify(payload), {
    status,
    headers: JSON_HEADERS
  });
}

/**
 * Minimal Cloudflare Worker entrypoint for an isolated staging scaffold.
 *
 * Only the non-sensitive scaffold health endpoint is implemented here.
 * Existing Vercel API routes are intentionally NOT proxied or ported yet.
 */
export async function handleRequest(request, env) {
  const url = new URL(request.url);

  if (url.pathname === "/api/cloudflare/health") {
    if (request.method !== "GET") {
      return new Response(null, {
        status: 405,
        headers: { ...JSON_HEADERS, Allow: "GET" }
      });
    }

    return json({
      status: "ok",
      service: "albiruni-studio-staging-scaffold",
      phase: "static-assets-and-router-foundation"
    });
  }

  // Fail closed while Vercel-specific routes are being ported and tested.
  if (url.pathname === "/api" || url.pathname.startsWith("/api/")) {
    return json({ error: "ROUTE_NOT_MIGRATED" }, 404);
  }

  if (!env?.ASSETS || typeof env.ASSETS.fetch !== "function") {
    return json({ error: "STATIC_ASSETS_UNAVAILABLE" }, 503);
  }

  // Preserve the existing public URL aliases without copying Vercel routing.
  // These paths resolve only to files that already exist inside public/.
  const staticAliases = new Map([
    ["/office", "/office.html"],
    ["/office/", "/office.html"],
    ["/login", "/login.html"]
  ]);
  const target = staticAliases.get(url.pathname);
  if (target && (request.method === "GET" || request.method === "HEAD")) {
    return env.ASSETS.fetch(new Request(new URL(target, url), request));
  }

  return env.ASSETS.fetch(request);
}

export default {
  fetch(request, env) {
    return handleRequest(request, env);
  }
};
