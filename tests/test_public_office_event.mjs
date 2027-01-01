import test from "node:test";
import assert from "node:assert/strict";
import { mergeEvent, readBlobState } from "../api/public-office-event.mjs";

test("missing Blob returns the bundled seed snapshot for first event write", async () => {
  const seed = { schema_version:3, updated_at:null, agents:{}, videos:[], summary:{} };
  const result = await readBlobState(async () => null, () => seed);
  assert.equal(result.snapshot, seed);
  assert.equal(result.etag, null);
});

test("existing Blob reads the SDK ETag from blob.etag", async () => {
  const snapshot = { schema_version:3, updated_at:"2026-12-02T00:00:00.000Z", agents:{}, videos:[], summary:{} };
  const stream = new Response(JSON.stringify(snapshot)).body;
  const result = await readBlobState(async () => ({
    stream,
    blob: { etag:"sdk-etag-v1" }
  }), () => { throw new Error("fallback must not run"); });
  assert.deepEqual(result.snapshot, snapshot);
  assert.equal(result.etag, "sdk-etag-v1");
});

test("unexpected Blob read errors do not silently fall back", async () => {
  await assert.rejects(
    () => readBlobState(async () => { throw new Error("permission denied"); }, () => ({})),
    /permission denied/
  );
});

test("newer event updates only its own stage and preserves private snapshot fields", () => {
  const current = {
    schema_version: 3,
    updated_at: "2026-12-01T22:00:00.000Z",
    agents: {
      peneliti: { state: "idle", updated_at: "2026-12-01T21:59:00.000Z" },
      ceo: { state: "waiting", updated_at: "2026-12-01T21:58:00.000Z" }
    },
    videos: [{ id: "private-id", title: "private title" }],
    summary: { waiting_total: 1 }
  };
  const result = mergeEvent(current, {
    stage: "peneliti", state: "working", at: "2026-12-01T22:01:00.000Z"
  });
  assert.equal(result.stale, false);
  assert.equal(result.next.agents.peneliti.state, "working");
  assert.equal(result.next.agents.ceo.state, "waiting");
  assert.deepEqual(result.next.videos, current.videos);
  assert.deepEqual(result.next.summary, current.summary);
  assert.equal(result.next.updated_at, "2026-12-01T22:01:00.000Z");
});

test("older or duplicate event cannot overwrite a newer stage state", () => {
  const current = {
    schema_version: 3,
    updated_at: "2026-12-01T22:05:00.000Z",
    agents: {
      editor: { state: "idle", updated_at: "2026-12-01T22:05:00.000Z" }
    },
    videos: [],
    summary: {}
  };
  const older = mergeEvent(current, {
    stage: "editor", state: "working", at: "2026-12-01T22:04:00.000Z"
  });
  const duplicate = mergeEvent(current, {
    stage: "editor", state: "working", at: "2026-12-01T22:05:00.000Z"
  });
  assert.equal(older.stale, true);
  assert.equal(duplicate.stale, true);
  assert.equal(older.next, current);
  assert.equal(duplicate.next, current);
  assert.equal(current.agents.editor.state, "idle");
});

test("event for another stage is accepted without moving global updated_at backwards", () => {
  const current = {
    schema_version: 3,
    updated_at: "2026-12-01T22:05:00.000Z",
    agents: {},
    videos: [],
    summary: {}
  };
  const result = mergeEvent(current, {
    stage: "arsip", state: "working", at: "2026-12-01T22:04:30.000Z"
  });
  assert.equal(result.stale, false);
  assert.equal(result.next.agents.arsip.state, "working");
  assert.equal(result.next.updated_at, current.updated_at);
});

test("concurrent writes retry with the latest ETag and preserve both stage updates", async () => {
  const { applyEvent } = await import("../api/public-office-event.mjs");
  let snapshot = { schema_version:3, updated_at:"2026-12-02T00:00:00.000Z", agents:{}, videos:[], summary:{} };
  let version = 1;
  let firstReads = 0;
  let releaseReads;
  const readBarrier = new Promise(resolve => { releaseReads = resolve; });
  const storage = {
    async read() {
      const observed = { snapshot:structuredClone(snapshot), etag:String(version) };
      firstReads++;
      if (firstReads === 2) releaseReads();
      if (firstReads <= 2) await readBarrier;
      return observed;
    },
    async write(next, etag) {
      if (etag !== String(version)) {
        const error = new Error("etag conflict");
        error.status = 412;
        throw error;
      }
      snapshot = structuredClone(next);
      version++;
    }
  };
  const [one,two] = await Promise.all([
    applyEvent({stage:"peneliti",state:"working",at:"2026-12-02T00:00:01.000Z"},storage),
    applyEvent({stage:"editor",state:"working",at:"2026-12-02T00:00:02.000Z"},storage)
  ]);
  assert.equal(one.accepted,true);
  assert.equal(two.accepted,true);
  assert.equal(snapshot.agents.peneliti.state,"working");
  assert.equal(snapshot.agents.editor.state,"working");
  assert.ok(one.attempts + two.attempts >= 3);
});

test("simultaneous first Blob creation retries after blob_already_exists and preserves both events", async () => {
  const { applyEvent } = await import("../api/public-office-event.mjs");
  const seed = { schema_version:3, updated_at:null, agents:{}, videos:[], summary:{} };
  let snapshot = null;
  let etag = null;
  let reads = 0;
  let writes = 0;
  const storage = {
    async read() {
      reads++;
      return snapshot
        ? { snapshot:structuredClone(snapshot), etag }
        : { snapshot:structuredClone(seed), etag:null };
    },
    async write(next, observedEtag) {
      writes++;
      if (observedEtag === null && snapshot === null) {
        // Simulate another request winning the initial create between read and put.
        snapshot = {
          ...structuredClone(seed),
          updated_at:"2026-12-02T00:00:00.500Z",
          agents:{peneliti:{state:"working",updated_at:"2026-12-02T00:00:00.500Z"}}
        };
        etag = "created-by-concurrent-writer";
        const error = new Error("Blob already exists");
        error.code = "blob_already_exists";
        throw error;
      }
      assert.equal(observedEtag, etag);
      snapshot = structuredClone(next);
      etag = "etag-after-retry";
    }
  };
  const result = await applyEvent({
    stage:"editor", state:"working", at:"2026-12-02T00:00:01.000Z"
  }, storage);
  assert.equal(result.accepted, true);
  assert.equal(result.stale, false);
  assert.equal(result.attempts, 2);
  assert.equal(reads, 2);
  assert.equal(writes, 2);
  assert.equal(snapshot.agents.peneliti.state, "working");
  assert.equal(snapshot.agents.editor.state, "working");
});


test("transient Blob 503 retries with bounded backoff and succeeds", async () => {
  const { applyEvent } = await import("../api/public-office-event.mjs");
  let reads = 0, writes = 0;
  const snapshot = { schema_version:3, updated_at:null, agents:{}, videos:[], summary:{} };
  const waits = [];
  const storage = {
    async read() { reads++; return { snapshot, etag:"v1" }; },
    async write() {
      writes++;
      if (writes < 3) { const error = new Error("Blob temporarily unavailable"); error.status = 503; throw error; }
    }
  };
  const result = await applyEvent(
    {stage:"penulis",state:"working",at:"2026-12-02T00:00:01.000Z"},
    storage, 5, async ms => waits.push(ms)
  );
  assert.equal(result.accepted, true);
  assert.equal(result.attempts, 3);
  assert.equal(reads, 3);
  assert.deepEqual(waits, [100, 200]);
});

test("permanent Blob client errors are not retried", async () => {
  const { applyEvent } = await import("../api/public-office-event.mjs");
  let reads = 0, writes = 0;
  const storage = {
    async read() { reads++; return { snapshot:{schema_version:3,updated_at:null,agents:{},videos:[],summary:{}}, etag:"v1" }; },
    async write() { writes++; const error = new Error("forbidden"); error.status = 403; throw error; }
  };
  await assert.rejects(
    () => applyEvent({stage:"penulis",state:"working",at:"2026-12-02T00:00:01.000Z"},storage,5,async()=>{}),
    /forbidden/
  );
  assert.equal(reads, 1);
  assert.equal(writes, 1);
});
