import test from "node:test";
import assert from "node:assert/strict";
import { handleRequest } from "../cloudflare/worker/src/index.mjs";

function request(path, method = "GET") {
  return new Request("https://albiruni-studio-staging.example.workers.dev" + path, { method });
}

test("Cloudflare scaffold health endpoint returns only non-sensitive metadata", async () => {
  const response = await handleRequest(request("/api/cloudflare/health"), {});
  assert.equal(response.status, 200);
  assert.equal(response.headers.get("cache-control"), "no-store, max-age=0");
  assert.equal(response.headers.get("x-content-type-options"), "nosniff");
  assert.deepEqual(await response.json(), {
    status: "ok",
    service: "albiruni-studio-staging-scaffold",
    phase: "static-assets-and-router-foundation"
  });
});

test("Cloudflare scaffold health endpoint rejects non-GET methods", async () => {
  const response = await handleRequest(request("/api/cloudflare/health", "POST"), {});
  assert.equal(response.status, 405);
  assert.equal(response.headers.get("allow"), "GET");
});

test("unported API routes fail closed and are never served as static files", async () => {
  let assetFetchCalled = false;
  const response = await handleRequest(request("/api/ceo"), {
    ASSETS: { fetch: async () => { assetFetchCalled = true; return new Response("asset"); } }
  });
  assert.equal(response.status, 404);
  assert.deepEqual(await response.json(), { error: "ROUTE_NOT_MIGRATED" });
  assert.equal(assetFetchCalled, false);
});

test("non-API requests are delegated to the static asset binding", async () => {
  const expected = new Response("public landing page", { status: 200 });
  let received;
  const response = await handleRequest(request("/"), {
    ASSETS: { fetch: async value => { received = value; return expected; } }
  });
  assert.equal(response, expected);
  assert.equal(received.url, "https://albiruni-studio-staging.example.workers.dev/");
});

test("static asset requests fail closed if the asset binding is missing", async () => {
  const response = await handleRequest(request("/"), {});
  assert.equal(response.status, 503);
  assert.deepEqual(await response.json(), { error: "STATIC_ASSETS_UNAVAILABLE" });
});

test("existing public office and login aliases map only to public HTML assets", async () => {
  const seen = [];
  const assets = { fetch: async value => { seen.push(new URL(value.url).pathname); return new Response("ok"); } };
  for (const path of ["/office", "/office/", "/login"]) {
    const response = await handleRequest(request(path), { ASSETS: assets });
    assert.equal(response.status, 200);
  }
  assert.deepEqual(seen, ["/office.html", "/office.html", "/login.html"]);
});
