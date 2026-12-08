const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const projectManifestQueue = require("../api/_lib/manifest-queue.cjs");

function fixture() {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "ceo-queue-"));
  const dir = path.join(root, "state", "manifests");
  fs.mkdirSync(dir, { recursive: true });
  return { root, dir };
}
function write(dir, name, manifest) {
  fs.writeFileSync(path.join(dir, name + ".json"), JSON.stringify(manifest));
}
const base = {
  schema_version: 2,
  updated_at: "2026-12-06T11:01:51+07:00",
  next_run_at: "2026-12-06T11:15:00+07:00",
  summary: { waiting_total: 2 },
  agents: { ceo: { note: "2 video menunggu review" } },
  videos: [{ id: "stale", title: "Data lama", stage: "ceo", status: "waiting" }]
};

test("current manifests replace stale queue and hide approval/private metadata", () => {
  const { root, dir } = fixture();
  try {
    write(dir, "waiting", {
      id: "waiting", title: "Menunggu CEO", stage: "ceo", status: "waiting",
      updated_at: "2026-12-08T09:00:00+07:00", note: "Menunggu persetujuan",
      approval: { decision: "pending", signature: "secret" }, youtube_id: "private-id"
    });
    write(dir, "uploaded", {
      id: "uploaded", title: "Sudah diunggah", stage: "publisher", status: "scheduled",
      updated_at: "2026-12-08T08:00:00+07:00", note: "PRIVATE",
      approval: { decision: "approved", signature: "secret" }, youtube_id: "yt-private-id"
    });
    write(dir, "published", {
      id: "published", title: "Sudah tayang", stage: "publisher", status: "published",
      updated_at: "2026-12-07T08:00:00+07:00", youtube_id: "yt-public-id"
    });
    write(dir, "archived", {
      id: "archived", title: "Arsip", stage: "ceo", status: "waiting", archived: true
    });

    const result = projectManifestQueue(base, root);
    assert.equal(result.summary.waiting_total, 1);
    assert.deepEqual(result.videos.map((video) => video.id), ["waiting", "published", "uploaded"]);
    assert.equal(result.agents.ceo.note, "1 video menunggu review");
    assert.equal(JSON.stringify(result).includes("signature"), false);
    assert.equal(JSON.stringify(result).includes("youtube_id"), false);
    assert.equal(result.videos.some((video) => video.id === "stale"), false);
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
});

test("empty current manifest directory clears stale approval count", () => {
  const { root } = fixture();
  try {
    const result = projectManifestQueue(base, root);
    assert.equal(result.summary.waiting_total, 0);
    assert.deepEqual(result.videos, []);
    assert.equal(result.agents.ceo.note, "0 video menunggu review");
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
});

test("malformed manifest fails closed", () => {
  const { root, dir } = fixture();
  try {
    fs.writeFileSync(path.join(dir, "broken.json"), "{broken");
    assert.throws(() => projectManifestQueue(base, root));
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
});

test("duplicate manifest IDs fail closed", () => {
  const { root, dir } = fixture();
  try {
    const item = { id: "same", title: "Duplikat", stage: "ceo", status: "waiting", updated_at: "2026-12-08T09:00:00+07:00" };
    write(dir, "one", item);
    write(dir, "two", item);
    assert.throws(() => projectManifestQueue(base, root), /ID manifes ganda/);
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
});
