"use strict";
const crypto = require("node:crypto");

function configuration() {
  const baseUrl = String(process.env.NEON_AUTH_BASE_URL || "").replace(/\/$/, "");
  const jwksUrl = String(process.env.NEON_AUTH_JWKS_URL || (baseUrl ? baseUrl + "/.well-known/jwks.json" : ""));
  if (!/^https:\/\//.test(baseUrl) || !/^https:\/\//.test(jwksUrl)) throw new Error("NEON_AUTH_NOT_CONFIGURED");
  return { baseUrl, jwksUrl };
}

async function verifyToken(token) {
  const { baseUrl, jwksUrl } = configuration();
  const parts = String(token || "").split(".");
  if (parts.length !== 3) return null;
  let header, claims;
  try {
    header = JSON.parse(Buffer.from(parts[0], "base64url").toString("utf8"));
    claims = JSON.parse(Buffer.from(parts[1], "base64url").toString("utf8"));
  } catch { return null; }
  if (header.alg !== "EdDSA" || typeof header.kid !== "string") return null;

  const response = await fetch(jwksUrl, {
    headers: { accept: "application/json" },
    signal: AbortSignal.timeout(8000)
  });
  if (!response.ok) throw new Error("NEON_AUTH_JWKS_UNAVAILABLE");
  const jwks = await response.json();
  const jwk = (jwks.keys || []).find(key =>
    key.kid === header.kid && key.kty === "OKP" && key.crv === "Ed25519" &&
    (!key.use || key.use === "sig")
  );
  if (!jwk) return null;
  let publicKey;
  try { publicKey = crypto.createPublicKey({ key: jwk, format: "jwk" }); } catch { return null; }
  if (!crypto.verify(null, Buffer.from(parts[0] + "." + parts[1]), publicKey, Buffer.from(parts[2], "base64url"))) return null;

  const now = Math.floor(Date.now() / 1000);
  if (claims.iss !== baseUrl || !Number.isFinite(claims.exp) || claims.exp <= now ||
      !Number.isFinite(claims.iat) || claims.iat > now + 60 || claims.iat < now - 900 ||
      typeof claims.sub !== "string" || !claims.sub ||
      typeof claims.email !== "string" ||
      !([true, "true"].includes(claims.email_verified) || [true, "true"].includes(claims.emailVerified))) return null;
  const allowedEmail = String(process.env.CEO_GOOGLE_EMAIL || "").trim().toLowerCase();
  if (!allowedEmail || claims.email.trim().toLowerCase() !== allowedEmail) return null;
  return { sub: claims.sub, email: claims.email.trim().toLowerCase(), exp: claims.exp };
}

function sameOrigin(req) {
  const origin = String(req.headers.origin || "");
  const host = String(req.headers["x-forwarded-host"] || req.headers.host || "").split(",")[0].trim();
  const proto = String(req.headers["x-forwarded-proto"] || "https").split(",")[0].trim();
  if (!origin || !host || proto !== "https") return false;
  try {
    const parsed = new URL(origin);
    return parsed.protocol === "https:" && parsed.host.toLowerCase() === host.toLowerCase();
  } catch { return false; }
}

module.exports = { configuration, verifyToken, sameOrigin };
