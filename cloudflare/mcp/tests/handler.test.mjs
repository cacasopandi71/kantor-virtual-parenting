import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import worker from "../src/index.mjs";

const fixture = JSON.parse(readFileSync(
  new URL("../../worker/fixtures/public-office-synthetic-v3.json", import.meta.url),
  "utf8"
));
const now = Date.parse(fixture.updated_at);
const env = {
  PUBLIC_OFFICE_STATE: {
    async get(key) {
      assert.equal(key, "live-state.json");
      return JSON.stringify(fixture);
    }
  }
};

async function rpc(method, id, params = {}) {
  const response = await worker.fetch(new Request("https://mcp.test/mcp", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json, text/event-stream",
      "MCP-Protocol-Version": "2026-07-28",
      "Mcp-Method": method,
      ...(params.name ? { "Mcp-Name": params.name } : {})
    },
    body: JSON.stringify({
      jsonrpc: "2.0",
      id,
      method,
      params: {
        ...params,
        _meta: {
          "io.modelcontextprotocol/protocolVersion": "2026-07-28",
          "io.modelcontextprotocol/clientInfo": {
            name: "albiruni-protocol-smoke-test",
            version: "1.0.0"
          },
          "io.modelcontextprotocol/clientCapabilities": {}
        }
      }
    })
  }), env, {});
  const raw = await response.text();
  assert.equal(response.status, 200, raw);
  if (response.headers.get("content-type")?.includes("text/event-stream")) {
    const data = raw.split("\n").filter(line => line.startsWith("data:"))
      .map(line => line.slice(5).trim()).filter(Boolean);
    assert.ok(data.length, "MCP response must contain an SSE data frame");
    return JSON.parse(data[data.length - 1]);
  }
  return JSON.parse(raw);
}

test("Worker exposes a no-store, noindex health endpoint and rejects unknown routes", async () => {
  const health = await worker.fetch(new Request("https://mcp.test/health"), env, {});
  assert.equal(health.status, 200);
  assert.equal(health.headers.get("cache-control"), "no-store");
  assert.match(health.headers.get("x-robots-tag") || "", /noindex/i);
  assert.deepEqual(await health.json(), {
    service: "albiruni-studio-readonly-mcp",
    status: "ok",
    tools: 3,
    access: "read-only"
  });
  const missing = await worker.fetch(new Request("https://mcp.test/private"), env, {});
  assert.equal(missing.status, 404);
});

test("Streamable HTTP lists exactly the three read-only MCP tools", async () => {
  const listed = await rpc("tools/list", 2);
  assert.equal(listed.jsonrpc, "2.0");
  assert.deepEqual(
    listed.result.tools.map(tool => tool.name).sort(),
    ["get_public_office_activity", "get_system_health", "get_workflow_summary"].sort()
  );
});

test("Streamable HTTP invokes a read-only tool and returns sanitized telemetry", async () => {
  const called = await rpc("tools/call", 3, {
    name: "get_public_office_activity",
    arguments: {}
  });
  assert.equal(called.jsonrpc, "2.0");
  assert.equal(called.id, 3);
  assert.equal(called.result.isError, undefined);
  const payload = JSON.parse(called.result.content[0].text);
  assert.equal(payload.status, "available");
  assert.equal(payload.activities.length, 12);
  const serialized = JSON.stringify(payload).toLowerCase();
  for (const forbidden of [
    "synthetic_test_data_only", "fixture_only", "email", "private",
    "secret", "drive.google.com", "youtube.com", "content_id", "prompt"
  ]) assert.equal(serialized.includes(forbidden), false, `leaked ${forbidden}`);
});

test("MCP endpoint rejects browser Origins outside the handler allowlist", async () => {
  const rejected = await worker.fetch(new Request("https://mcp.test/mcp", {
    method: "POST",
    headers: {
      Origin: "https://attacker.example",
      "Content-Type": "application/json",
      Accept: "application/json, text/event-stream"
    },
    body: JSON.stringify({ jsonrpc: "2.0", id: 9, method: "tools/list", params: {} })
  }), env, {});
  assert.equal(rejected.status, 403);
});

test("MCP endpoint uses POST-only stateless transport", async () => {
  const rejected = await worker.fetch(new Request("https://mcp.test/mcp", {
    method: "GET"
  }), env, {});
  assert.equal(rejected.status, 405);
});
