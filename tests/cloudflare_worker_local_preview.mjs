import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { mkdtempSync, readFileSync, writeFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const root = process.cwd();
const config = "cloudflare/worker/wrangler.local-preview.jsonc";
const fixturePath = "cloudflare/worker/fixtures/public-office-synthetic-v3.json";
const tempDir = mkdtempSync(join(tmpdir(), "albiruni-worker-preview-"));
const dynamicFixturePath = join(tempDir, "live-state.json");
const port = 8787;
const baseUrl = `http://127.0.0.1:${port}`;
let server;

function run(command, args) {
  return new Promise((resolveRun, rejectRun) => {
    const child = spawn(command, args, { cwd: root, stdio: "inherit" });
    child.once("error", rejectRun);
    child.once("exit", code => code === 0 ? resolveRun() : rejectRun(new Error(`${command} exited ${code}`)));
  });
}
async function waitForServer() {
  const deadline = Date.now() + 45_000;
  let lastError;
  while (Date.now() < deadline) {
    if (server.exitCode !== null) throw new Error(`Wrangler dev exited early: ${server.exitCode}`);
    try {
      const response = await fetch(`${baseUrl}/api/cloudflare/health`);
      if (response.ok) return;
    } catch (error) {
      lastError = error;
    }
    await new Promise(resolveWait => setTimeout(resolveWait, 500));
  }
  throw new Error(`Wrangler dev did not become ready: ${lastError ?? "timeout"}`);
}

try {
  const fixture = JSON.parse(readFileSync(fixturePath, "utf8"));
  assert.equal(fixture._fixture, "SYNTHETIC_TEST_DATA_ONLY");
  fixture.updated_at = new Date().toISOString();
  writeFileSync(dynamicFixturePath, JSON.stringify(fixture));

  // --local is mandatory: this writes only to Wrangler's local KV emulator.
  await run("npx", ["--yes", "wrangler@4", "kv", "key", "put", "live-state.json",
    "--binding=PUBLIC_OFFICE_STATE", `--path=${dynamicFixturePath}`, "--local", "--config", config]);

  server = spawn("npx", ["--yes", "wrangler@4", "dev", "--local", "--ip", "127.0.0.1",
    "--port", String(port), "--config", config], { cwd: root, stdio: "inherit" });
  await waitForServer();

  const health = await fetch(`${baseUrl}/api/cloudflare/health`);
  assert.equal(health.status, 200);
  assert.equal(health.headers.get("x-robots-tag"), "noindex, nofollow");

  const officeResponse = await fetch(`${baseUrl}/api/public-office`);
  assert.equal(officeResponse.status, 200);
  assert.equal(officeResponse.headers.get("cache-control"), "no-store, max-age=0");
  const office = await officeResponse.json();
  assert.equal(office.freshness, "live");
  assert.equal(office.activities.length, 12);
  assert.equal(office.summary.waiting_review, 1);
  const serialized = JSON.stringify(office);
  for (const forbidden of ["SYNTHETIC_TEST_DATA_ONLY", "fixture_only", "private", "secret", "email", "drive.google.com"]) {
    assert.equal(serialized.toLowerCase().includes(forbidden.toLowerCase()), false, `public response leaked ${forbidden}`);
  }

  for (const path of ["/", "/office", "/login"]) {
    const response = await fetch(`${baseUrl}${path}`);
    assert.equal(response.status, 200, `asset route failed: ${path}`);
  }
  const unported = await fetch(`${baseUrl}/api/ceo`);
  assert.equal(unported.status, 404);
  assert.deepEqual(await unported.json(), { error: "ROUTE_NOT_MIGRATED" });

  for (const privatePath of ["/private/ceo-dashboard.html", "/private/status.json"]) {
    const response = await fetch(`${baseUrl}${privatePath}`);
    assert.equal(response.status, 404, `private file must not be served: ${privatePath}`);
  }

  console.log("Cloudflare local preview smoke test passed (synthetic fixture, local KV only).");
} finally {
  if (server && server.exitCode === null) {
    server.kill("SIGTERM");
    await new Promise(resolveStop => server.once("exit", resolveStop));
  }
  rmSync(tempDir, { recursive: true, force: true });
}
