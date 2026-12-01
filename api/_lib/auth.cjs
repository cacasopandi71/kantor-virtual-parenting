"use strict";
const crypto = require("node:crypto");

const SESSION_COOKIE = "kvp_ceo_session";
const FLOW_COOKIE = "kvp_google_oauth";
const SESSION_SECONDS = 8 * 60 * 60;
const FLOW_SECONDS = 10 * 60;

function secret() {
  const value = process.env.AUTH_SESSION_SECRET || "";
  if (Buffer.byteLength(value, "utf8") < 32) throw new Error("Auth is not configured");
  return value;
}
function b64(value) { return Buffer.from(value).toString("base64url"); }
function mac(value) { return crypto.createHmac("sha256", secret()).update(value).digest("base64url"); }
function signed(value) {
  const payload = b64(JSON.stringify(value));
  return payload + "." + mac(payload);
}
function verified(value) {
  if (typeof value !== "string") return null;
  const parts = value.split(".");
  if (parts.length !== 2) return null;
  const expected = Buffer.from(mac(parts[0]));
  const supplied = Buffer.from(parts[1]);
  if (expected.length !== supplied.length || !crypto.timingSafeEqual(expected, supplied)) return null;
  try { return JSON.parse(Buffer.from(parts[0], "base64url").toString("utf8")); } catch { return null; }
}
function cookies(req) {
  const raw = req.headers.cookie || "";
  const result = {};
  for (const item of raw.split(";").map(x => x.trim()).filter(Boolean)) {
    const i = item.indexOf("=");
    if (i < 1) continue;
    try { result[item.slice(0, i)] = decodeURIComponent(item.slice(i + 1)); } catch { /* malformed cookie is ignored */ }
  }
  return result;
}
function setCookie(res, name, value, maxAge) {
  const parts = [name + "=" + encodeURIComponent(value), "Path=/", "HttpOnly", "Secure", "SameSite=Lax", "Max-Age=" + maxAge];
  const prior = res.getHeader("Set-Cookie");
  res.setHeader("Set-Cookie", prior ? [].concat(prior, parts.join("; ")) : parts.join("; "));
}
function clearCookie(res, name) {
  const prior = res.getHeader("Set-Cookie");
  const value = name + "=; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=0";
  res.setHeader("Set-Cookie", prior ? [].concat(prior, value) : value);
}
function session(req) {
  let value;
  try { value = verified(cookies(req)[SESSION_COOKIE]); } catch { return null; }
  if (!value || value.role !== "ceo" || typeof value.sub !== "string" ||
      typeof value.email !== "string" || !Number.isFinite(value.exp) ||
      value.exp <= Math.floor(Date.now()/1000)) return null;
  const allow = (process.env.CEO_GOOGLE_EMAIL || "").trim().toLowerCase();
  if (!allow || value.email.toLowerCase() !== allow) return null;
  return value;
}
function requireConfig() {
  if (!process.env.GOOGLE_CLIENT_ID || !process.env.GOOGLE_CLIENT_SECRET ||
      !process.env.CEO_GOOGLE_EMAIL || !process.env.APP_BASE_URL ||
      !/^https:\/\//.test(process.env.APP_BASE_URL) || process.env.APP_BASE_URL.endsWith("/")) {
    throw new Error("Auth is not configured");
  }
  secret();
}
function redirect(res, location) {
  res.statusCode = 302; res.setHeader("Location", location); res.setHeader("Cache-Control", "no-store"); res.end();
}
function securityHeaders(res) {
  res.setHeader("Cache-Control", "no-store, private");
  res.setHeader("X-Content-Type-Options", "nosniff");
  res.setHeader("X-Frame-Options", "DENY");
  res.setHeader("Referrer-Policy", "no-referrer");
  res.setHeader("Permissions-Policy", "camera=(), microphone=(), geolocation=()");
}
module.exports = { SESSION_COOKIE, FLOW_COOKIE, SESSION_SECONDS, FLOW_SECONDS, signed, verified, cookies, setCookie, clearCookie, session, requireConfig, redirect, securityHeaders };
