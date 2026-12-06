import { Buffer } from "node:buffer";

const ROUTES = {
  "/api/auth/google": () => import("../../api/auth/google.mjs"),
  "/api/auth/callback": () => import("../../api/auth/callback.mjs"),
  "/api/auth/logout": () => import("../../api/auth/logout.mjs"),
  "/api/auth/neon-config": () => import("../../api/auth/neon-config.mjs"),
  "/api/auth/neon-session": () => import("../../api/auth/neon-session.mjs"),
  "/ceo": () => import("../../api/ceo.mjs"),
  "/ceo/status": () => import("../../api/ceo-status.mjs"),
  "/api/ceo-approve": () => import("../../api/ceo-approve.mjs"),
};

const ENV_KEYS = [
  "GOOGLE_CLIENT_ID",
  "GOOGLE_CLIENT_SECRET",
  "CEO_GOOGLE_EMAIL",
  "AUTH_SESSION_SECRET",
  "APP_BASE_URL",
  "NEON_AUTH_BASE_URL",
  "NEON_AUTH_JWKS_URL",
  "GITHUB_ACTIONS_TOKEN",
  "CEO_APPROVAL_SIGNING_SECRET",
  "DRIVE_BRIDGE_URL",
  "DRIVE_BRIDGE_APPROVAL_SECRET",
];

function loadEnvironment() {
  for (const key of ENV_KEYS) {
    const value = globalThis.Netlify?.env?.get?.(key);
    if (typeof value === "string" && value.length) process.env[key] = value;
  }
  // Netlify previews must never be treated as production for CEO approvals.
  process.env.VERCEL_ENV = "preview";
}

function createResponseAdapter() {
  const headers = new Map();
  return {
    statusCode: 200,
    setHeader(name, value) { headers.set(String(name).toLowerCase(), { name: String(name), value }); },
    getHeader(name) { return headers.get(String(name).toLowerCase())?.value; },
    end(value = "") {
      this.body = value;
      this.ended = true;
    },
    toResponse() {
      const outputHeaders = new Headers();
      for (const { name, value } of headers.values()) {
        if (Array.isArray(value)) {
          for (const item of value) outputHeaders.append(name, String(item));
        } else if (value !== undefined && value !== null) {
          outputHeaders.set(name, String(value));
        }
      }
      return new Response(this.body === undefined ? null : this.body, {
        status: this.statusCode,
        headers: outputHeaders,
      });
    },
  };
}

export default async function handler(request) {
  loadEnvironment();
  const url = new URL(request.url);
  const loadHandler = ROUTES[url.pathname];
  if (!loadHandler) return new Response("Not Found", { status: 404 });

  const module = await loadHandler();
  const reqHeaders = {};
  request.headers.forEach((value, key) => { reqHeaders[key.toLowerCase()] = value; });
  const req = {
    method: request.method,
    url: url.pathname + url.search,
    headers: reqHeaders,
  };
  if (request.method !== "GET" && request.method !== "HEAD") {
    req.body = await request.text();
  }

  const res = createResponseAdapter();
  try {
    await module.default(req, res);
    if (!res.ended) res.end("");
    return res.toResponse();
  } catch {
    return Response.json({ error: "INTERNAL_SERVER_ERROR" }, {
      status: 500,
      headers: { "Cache-Control": "no-store" },
    });
  }
}

export const config = {
  path: Object.keys(ROUTES),
};
