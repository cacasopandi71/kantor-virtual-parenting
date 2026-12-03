import test from "node:test";
import assert from "node:assert/strict";
import { loadSnapshot, project } from "../api/public-office.mjs";

test("public projection exposes real workflow states but strips private fields", () => {
  const source = {
    schema_version: 2,
    updated_at: new Date().toISOString(),
    next_run_at: new Date(Date.now() + 60000).toISOString(),
    summary: { waiting_total: 1 },
    links: { review_folder: "https://drive.google.com/drive/folders/private" },
    services: { groq: { state: "ok", used: 0.8, note: "private quota" } },
    agents: {
      peneliti: { state: "working", note: "private task note" },
      ceo: { state: "waiting", note: "private approval note" }
    },
    videos: [{
      id: "private-job-id", title: "Private unreleased video title",
      stage: "ceo", status: "waiting", note: "private rejection context",
      url: "https://drive.google.com/file/d/private-file/view",
      updated_at: new Date().toISOString(),
      approval: { decided_by: "private@example.com", sha256: "secret" }
    }]
  };
  const output = project(source);
  assert.equal(output.freshness, "live");
  assert.equal(output.summary.waiting_review, 1);
  assert.equal(output.activities.find(x => x.id === "peneliti").state, "working");
  assert.equal(output.activities.find(x => x.id === "ceo").state, "waiting");
  const serialized = JSON.stringify(output);
  for (const secret of ["private-job-id", "Private unreleased video title",
    "private rejection context", "private-file", "private@example.com",
    "private quota", "private approval note", "sha256"]) {
    assert.equal(serialized.includes(secret), false, "leaked " + secret);
  }
  assert.deepEqual(Object.keys(output).sort(),
    ["activities", "age_seconds", "freshness", "schema_version", "summary", "updated_at"].sort());
});

test("public projection marks stale snapshots and does not invent missing activity", () => {
  const source = {
    schema_version: 2,
    updated_at: new Date(Date.now() - 3 * 60 * 60 * 1000).toISOString(),
    agents: {}, videos: [], summary: {}
  };
  const output = project(source);
  assert.equal(output.freshness, "stale");
  assert.ok(output.activities.every(x => x.state === "unknown"));
});

test("live schema exposes stage status and only aggregate-safe fields", () => {
  const source = {
    schema_version: 3,
    updated_at: new Date().toISOString(),
    agents: {
      peneliti: { state: "working", updated_at: new Date().toISOString() },
      penulis: { state: "idle" },
      ceo: { state: "waiting" }
    },
    summary: { waiting_total: 2 }
  };
  const output = project(source);
  assert.equal(output.freshness, "live");
  assert.equal(output.summary.active_work_items, 1);
  assert.equal(output.summary.waiting_review, 2);
  assert.equal(output.activities.find(x => x.id === "peneliti").state, "working");
  assert.equal(output.activities.find(x => x.id === "ceo").state, "waiting");
  assert.equal(JSON.stringify(output).includes("updated_at"), true);
  assert.equal(JSON.stringify(output).includes("email"), false);
});


test("missing live Blob uses the bundled seed snapshot", async () => {
  const seed = { schema_version: 2, agents: {}, videos: [], summary: {} };
  const result = await loadSnapshot(async () => null, () => seed);
  assert.equal(result, seed);
});

test("existing live Blob is used instead of the bundled snapshot", async () => {
  const live = { schema_version: 3, updated_at: "2026-12-03T00:00:00.000Z", agents: {}, videos: [], summary: {} };
  const stream = new Response(JSON.stringify(live)).body;
  const result = await loadSnapshot(
    async () => ({ stream }),
    () => { throw new Error("fallback must not run"); }
  );
  assert.deepEqual(result, live);
});

test("Blob permission and network errors do not silently fall back to stale bundled status", async () => {
  for (const error of [
    Object.assign(new Error("permission denied"), { status: 403 }),
    Object.assign(new Error("service unavailable"), { status: 503 }),
    new Error("network timeout")
  ]) {
    let fallbackCalled = false;
    await assert.rejects(
      () => loadSnapshot(async () => { throw error; }, () => {
        fallbackCalled = true;
        return { schema_version: 2, agents: {}, videos: [], summary: {} };
      }),
      error
    );
    assert.equal(fallbackCalled, false);
  }
});

test("malformed live Blob data does not fall back to a stale snapshot", async () => {
  const stream = new Response("{not-json").body;
  let fallbackCalled = false;
  await assert.rejects(
    () => loadSnapshot(async () => ({ stream }), () => {
      fallbackCalled = true;
      return {};
    }),
    SyntaxError
  );
  assert.equal(fallbackCalled, false);
});
