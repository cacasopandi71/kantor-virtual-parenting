import test from "node:test";
import assert from "node:assert/strict";
import { mergeEvent } from "../api/public-office-event.mjs";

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
