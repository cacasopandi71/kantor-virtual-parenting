import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import {
  getPublicOfficeActivity,
  getSystemHealth,
  getWorkflowSummary
} from "../src/tools.mjs";

const fixture = JSON.parse(readFileSync(
  new URL("../../worker/fixtures/public-office-synthetic-v3.json", import.meta.url),
  "utf8"
));
const now = Date.parse(fixture.updated_at);
const envWithFixture = {
  PUBLIC_OFFICE_STATE: {
    async get(key) {
      assert.equal(key, "live-state.json");
      return JSON.stringify(fixture);
    }
  }
};

test("public activity tool returns only the sanitized projection", async () => {
  const result = await getPublicOfficeActivity(envWithFixture, now);
  assert.equal(result.status, "available");
  assert.equal(result.activities.length, 12);
  assert.equal(result.summary.waiting_review, 1);
  const serialized = JSON.stringify(result).toLowerCase();
  for (const forbidden of [
    "synthetic_test_data_only", "fixture_only", "email", "private",
    "secret", "drive.google.com", "youtube.com", "content_id", "prompt"
  ]) assert.equal(serialized.includes(forbidden), false, `leaked ${forbidden}`);
});

test("health tool describes telemetry freshness without overstating infrastructure health", async () => {
  const result = await getSystemHealth(envWithFixture, now);
  assert.equal(result.status, "available");
  assert.equal(result.data_freshness, "live");
  assert.match(result.note, /bukan pemeriksaan seluruh infrastruktur/i);
});

test("workflow tool returns aggregates, not content or employee records", async () => {
  const result = await getWorkflowSummary(envWithFixture, now);
  assert.equal(result.status, "available");
  assert.equal(result.role_state_counts.working, 3);
  assert.equal(result.role_state_counts.waiting, 1);
  assert.equal(result.role_state_counts.unknown, 1);
  assert.equal(Object.keys(result).includes("activities"), false);
});

test("all tools fail closed when the staging KV binding is missing", async () => {
  assert.equal((await getPublicOfficeActivity({}, now)).status, "unavailable");
  assert.equal((await getSystemHealth({}, now)).status, "unknown");
  assert.equal((await getWorkflowSummary({}, now)).status, "unavailable");
});

test("all tools fail closed for malformed snapshots and KV errors", async () => {
  const malformed = { PUBLIC_OFFICE_STATE: { async get() { return "{bad"; } } };
  const broken = { PUBLIC_OFFICE_STATE: { async get() { throw new Error("secret storage details"); } } };
  for (const env of [malformed, broken]) {
    assert.equal((await getPublicOfficeActivity(env, now)).status, "unavailable");
    assert.equal((await getWorkflowSummary(env, now)).status, "unavailable");
  }
});
