import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import backend, { config } from "../netlify/functions/backend.mjs";

test("Netlify backend exposes all CEO authentication and dashboard routes", () => {
  const routes = new Set(config.path);
  for (const route of [
    "/api/auth/google",
    "/api/auth/callback",
    "/api/auth/logout",
    "/api/auth/neon-config",
    "/api/auth/neon-session",
    "/ceo",
    "/ceo/status",
    "/api/ceo-approve",
  ]) assert.ok(routes.has(route), `Missing Netlify route: ${route}`);
});

test("unknown backend routes are not exposed", async () => {
  const response = await backend(new Request("https://example.net/not-a-route"));
  assert.equal(response.status, 404);
});

test("CEO dashboard does not become available when auth secrets are absent", async () => {
  const response = await backend(new Request("https://example.net/ceo"));
  assert.equal(response.status, 503);
  assert.match(await response.text(), /Autentikasi CEO belum dikonfigurasi/);
});

test("Google login fails closed when server-side OAuth configuration is absent", async () => {
  const response = await backend(new Request("https://example.net/api/auth/google"));
  assert.equal(response.status, 503);
  assert.match(await response.text(), /Login CEO belum dikonfigurasi/);
});

test("private dashboard data is included in function bundle and not published as static assets", async () => {
  const toml = await readFile(new URL("../netlify.toml", import.meta.url), "utf8");
  assert.match(toml, /included_files\s*=\s*\["private\/ceo-dashboard\.html",\s*"private\/status\.json"\]/);
  await assert.rejects(readFile(new URL("../public/status.json", import.meta.url)));
  await assert.rejects(readFile(new URL("../public/ceo-dashboard.html", import.meta.url)));
});
