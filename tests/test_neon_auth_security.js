"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const crypto = require("node:crypto");
const neon = require("../api/_lib/neon-auth.cjs");
const auth = require("../api/_lib/auth.cjs");

const BASE = "https://staging-auth.example.test/neondb/auth";
process.env.NEON_AUTH_BASE_URL = BASE;
process.env.NEON_AUTH_JWKS_URL = BASE + "/.well-known/jwks.json";
process.env.CEO_GOOGLE_EMAIL = "caca.sopandi@gmail.com";
process.env.AUTH_SESSION_SECRET = "unit-test-session-secret-with-more-than-32-bytes";
process.env.VERCEL_ENV = "preview";

const pair = crypto.generateKeyPairSync("ed25519");
const jwk = { ...pair.publicKey.export({ format: "jwk" }), kid: "neon-test-key", use: "sig", alg: "EdDSA" };

function makeToken(overrides = {}) {
  const now = Math.floor(Date.now() / 1000);
  const header = Buffer.from(JSON.stringify({ alg: "EdDSA", typ: "JWT", kid: jwk.kid })).toString("base64url");
  const claims = {
    iss: BASE, sub: "neon-user-123", email: "caca.sopandi@gmail.com",
    email_verified: true, iat: now, exp: now + 600, ...overrides
  };
  const payload = Buffer.from(JSON.stringify(claims)).toString("base64url");
  const input = header + "." + payload;
  return input + "." + crypto.sign(null, Buffer.from(input), pair.privateKey).toString("base64url");
}
function response() {
  return { headers: {}, statusCode: 200, body: null,
    setHeader(k,v) { this.headers[k] = v; },
    getHeader(k) { return this.headers[k]; },
    end(v) { this.body = v; }
  };
}
function request(token) {
  return { method: "POST", headers: {
    authorization: "Bearer " + token, origin: "https://staging.example.test",
    host: "staging.example.test", "x-forwarded-proto": "https"
  }, body: {} };
}

test("Neon JWT verifier accepts signed, current CEO identity", async () => {
  const originalFetch = global.fetch;
  global.fetch = async () => ({ ok: true, json: async () => ({ keys: [jwk] }) });
  try {
    const identity = await neon.verifyToken(makeToken());
    assert.deepEqual(identity.email, "caca.sopandi@gmail.com");
    assert.equal(identity.sub, "neon-user-123");
  } finally { global.fetch = originalFetch; }
});

test("Neon JWT verifier accepts the Better Auth camelCase verified-email claim", async () => {
  const originalFetch = global.fetch;
  global.fetch = async () => ({ ok: true, json: async () => ({ keys: [jwk] }) });
  try {
    const identity = await neon.verifyToken(makeToken({ email_verified: undefined, emailVerified: true }));
    assert.equal(identity.email, "caca.sopandi@gmail.com");
  } finally { global.fetch = originalFetch; }
});

test("Neon JWT verifier rejects tampered signatures and malformed tokens", async () => {
  const originalFetch = global.fetch;
  global.fetch = async () => ({ ok: true, json: async () => ({ keys: [jwk] }) });
  try {
    const token = makeToken();
    const parts = token.split(".");
    parts[2] = Buffer.alloc(64, 7).toString("base64url");
    assert.equal(await neon.verifyToken(parts.join(".")), null);
    assert.equal(await neon.verifyToken("not.a.jwt.extra"), null);
  } finally { global.fetch = originalFetch; }
});

test("Neon JWT verifier rejects a validly signed non-CEO identity", async () => {
  const originalFetch = global.fetch;
  global.fetch = async () => ({ ok: true, json: async () => ({ keys: [jwk] }) });
  try {
    assert.equal(await neon.verifyToken(makeToken({ email: "intruder@example.com" })), null);
  } finally { global.fetch = originalFetch; }
});

test("Neon JWT verifier rejects expired, wrong-issuer and unverified-email claims", async () => {
  const originalFetch = global.fetch;
  global.fetch = async () => ({ ok: true, json: async () => ({ keys: [jwk] }) });
  try {
    assert.equal(await neon.verifyToken(makeToken({ exp: 1 })), null);
    assert.equal(await neon.verifyToken(makeToken({ iss: "https://attacker.example" })), null);
    assert.equal(await neon.verifyToken(makeToken({ email_verified: false })), null);
  } finally { global.fetch = originalFetch; }
});

test("Neon session exchange issues the existing HttpOnly CEO session only for allowlisted JWT", async () => {
  const { default: handler } = await import("../api/auth/neon-session.mjs");
  const originalFetch = global.fetch;
  global.fetch = async () => ({ ok: true, json: async () => ({ keys: [jwk] }) });
  const res = response();
  try {
    await handler(request(makeToken()), res);
    assert.equal(res.statusCode, 200);
    const cookies = [].concat(res.headers["Set-Cookie"] || []);
    const item = cookies.find(value => value.startsWith(auth.SESSION_COOKIE + "="));
    assert.ok(item);
    assert.match(item, /HttpOnly/);
    const token = decodeURIComponent(item.split(";")[0].slice(auth.SESSION_COOKIE.length + 1));
    assert.equal(auth.session({ headers: { cookie: auth.SESSION_COOKIE + "=" + encodeURIComponent(token) } }).email,
      "caca.sopandi@gmail.com");
  } finally { global.fetch = originalFetch; }
});

test("Neon session exchange rejects non-CEO and cross-origin requests", async () => {
  const { default: handler } = await import("../api/auth/neon-session.mjs");
  const originalFetch = global.fetch;
  global.fetch = async () => ({ ok: true, json: async () => ({ keys: [jwk] }) });
  try {
    const denied = response();
    await handler(request(makeToken({ email: "intruder@example.com" })), denied);
    assert.equal(denied.statusCode, 403);
    const csrf = response();
    const req = request(makeToken());
    req.headers.origin = "https://evil.example";
    await handler(req, csrf);
    assert.equal(csrf.statusCode, 403);
    assert.equal(JSON.parse(csrf.body).error, "CSRF_REJECTED");
  } finally { global.fetch = originalFetch; }
});
