import crypto from "node:crypto";
import auth from "../_lib/auth.cjs";
import neon from "../_lib/neon-auth.cjs";
const { SESSION_COOKIE, SESSION_SECONDS, signed, setCookie, securityHeaders } = auth;
const { verifyToken, sameOrigin } = neon;

function send(res, status, body) {
  res.statusCode = status;
  res.setHeader("Content-Type", "application/json; charset=utf-8");
  return res.end(JSON.stringify(body));
}

export default async function handler(req, res) {
  securityHeaders(res);
  res.setHeader("Cache-Control", "no-store, private");
  if (req.method !== "POST") { res.setHeader("Allow", "POST"); return send(res, 405, { error: "METHOD_NOT_ALLOWED" }); }
  if (process.env.VERCEL_ENV !== "preview") return send(res, 404, { error: "NOT_FOUND" });
  if (!sameOrigin(req)) return send(res, 403, { error: "CSRF_REJECTED" });
  const authorization = String(req.headers.authorization || "");
  const match = authorization.match(/^Bearer ([A-Za-z0-9._~-]+)$/);
  if (!match) return send(res, 401, { error: "UNAUTHORIZED" });
  try {
    const identity = await verifyToken(match[1]);
    if (!identity) return send(res, 403, { error: "CEO_ACCOUNT_NOT_ALLOWED" });
    const sessionSecret = process.env.AUTH_SESSION_SECRET || "";
    if (Buffer.byteLength(sessionSecret, "utf8") < 32) return send(res, 503, { error: "AUTH_NOT_CONFIGURED" });
    const now = Math.floor(Date.now() / 1000);
    const expiresAt = Math.min(identity.exp, now + SESSION_SECONDS);
    const payload = signed({ role: "ceo", sub: identity.sub, email: identity.email, iat: now, exp: expiresAt, provider: "neon" });
    setCookie(res, SESSION_COOKIE, payload, Math.max(1, expiresAt - now));
    return send(res, 200, { authenticated: true, expiresAt });
  } catch (error) {
    const code = error?.message === "NEON_AUTH_NOT_CONFIGURED" || error?.message === "NEON_AUTH_JWKS_UNAVAILABLE"
      ? "AUTH_PROVIDER_UNAVAILABLE" : "AUTH_NOT_CONFIGURED";
    return send(res, 503, { error: code });
  }
}
