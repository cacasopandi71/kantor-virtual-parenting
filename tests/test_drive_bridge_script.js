"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const crypto = require("node:crypto");
const fs = require("node:fs");
const vm = require("node:vm");

const source = fs.readFileSync("apps-script/drive-bridge/Code.gs", "utf8");

function bridgeHarness(overrides = {}) {
  const folders = { waiting: "F_WAIT", approved: "F_APPROVED", rejected: "F_REJECTED" };
  const contentId = "paket-123";
  const videoId = "video-123";
  const manifestId = "manifest-123";
  const sha = "a".repeat(64);
  const files = {
    [videoId]: {
      id: videoId, name: contentId + ".mp4", mimeType: "video/mp4",
      parents: [folders.waiting], md5Checksum: "md5-video", size: "123", trashed: false
    },
    [manifestId]: {
      id: manifestId, name: contentId + ".json", mimeType: "application/json",
      parents: [folders.waiting], md5Checksum: "md5-json", size: "321", trashed: false
    }
  };
  const companion = {
    id: contentId, stage: "ceo", status: "waiting",
    video: { file_id: videoId, sha256: sha, md5: "md5-video" }
  };
  let patchCount = 0;
  const uploadSessions = [];
  const usedNonces = new Set();
  const props = {
    DRIVE_BRIDGE_SECRET: "test-drive-secret",
    DRIVE_BRIDGE_APPROVAL_SECRET: "test-drive-approval-secret-at-least-32-bytes",
    FOLDER_MENUNGGU: folders.waiting,
    FOLDER_DISETUJUI: folders.approved,
    FOLDER_DITOLAK: folders.rejected,
    ...(overrides.props || {})
  };
  const context = {
    console,
    JSON,
    String,
    Number,
    Math,
    Date,
    RegExp,
    encodeURIComponent,
    decodeURIComponent,
    PropertiesService: { getScriptProperties: () => ({ getProperty: key => props[key] || null, setProperty: (key, value) => { props[key] = String(value); }, deleteProperty: key => { delete props[key]; } }) },
    LockService: { getScriptLock: () => ({ waitLock() {}, releaseLock() {} }) },
    CacheService: { getScriptCache: () => ({
      get: key => usedNonces.has(key) ? "1" : null,
      put: key => usedNonces.add(key)
    }) },
    Utilities: {
      newBlob: value => ({ getBytes: () => [...Buffer.from(String(value), "utf8")] }),
      computeHmacSha256Signature: (value, secret) =>
        [...crypto.createHmac("sha256", secret).update(value).digest()].map(b => b > 127 ? b - 256 : b)
    },
    ScriptApp: { getOAuthToken: () => "test-oauth" },
    ContentService: {
      MimeType: { JSON: "application/json" },
      createTextOutput: value => ({ value, setMimeType() { return this; }, getContent() { return this.value; } })
    },
    UrlFetchApp: {
      fetch: (rawUrl, options = {}) => {
        const url = new URL(rawUrl);
        if (url.pathname.endsWith("/files") && url.searchParams.has("q")) {
          const query = url.searchParams.get("q");
          const keyMatch = query.match(/value='([a-f0-9]{64})'/);
          const key = keyMatch ? keyMatch[1] : "";
          const matches = Object.values(files).filter(file =>
            file.appProperties && file.appProperties.kvp_idempotency_key === key &&
            (file.parents || []).includes(folders.waiting)
          );
          return response(200, JSON.stringify({ files: matches }));
        }
        if (url.pathname.endsWith("/files") && url.searchParams.get("uploadType") === "resumable") {
          uploadSessions.push(JSON.parse(options.payload));
          return response(200, "", { Location: "https://upload.example/session" });
        }
        const match = url.pathname.match(/\/files\/([^/]+)$/);
        if (!match) throw new Error("Unexpected Drive API URL");
        const id = decodeURIComponent(match[1]);
        const file = files[id] || (Object.values(folders).includes(id)
          ? { id, name: "test-folder", mimeType: "application/vnd.google-apps.folder",
              capabilities: { canAddChildren: true }, parents: [] }
          : null);
        if (!file) return response(404, "not found");
        if (options.method === "patch") {
          patchCount++;
          const add = url.searchParams.get("addParents");
          const remove = url.searchParams.get("removeParents");
          file.parents = file.parents.filter(x => x !== remove);
          if (add && !file.parents.includes(add)) file.parents.push(add);
          return response(200, JSON.stringify({ id, parents: file.parents }));
        }
        if (url.searchParams.get("alt") === "media") {
          return response(200, JSON.stringify(overrides.companion || companion));
        }
        return response(200, JSON.stringify(file));
      }
    }
  };
  function response(code, body, headers = {}) {
    return { getResponseCode: () => code, getContentText: () => body, getContent: () => Buffer.from(body), getAllHeaders: () => headers };
  }
  vm.createContext(context);
  vm.runInContext(source, context);
  function post(payload, nonce = crypto.randomBytes(16).toString("hex"), secretOverride) {
    const timestamp = String(Math.floor(Date.now() / 1000));
    const payloadText = JSON.stringify(payload);
    const secret = secretOverride || (payload.action === "approve_and_move_pair"
      ? props.DRIVE_BRIDGE_APPROVAL_SECRET
      : props.DRIVE_BRIDGE_SECRET);
    const signature = crypto.createHmac("sha256", secret || "missing-test-secret")
      .update(timestamp + "\n" + nonce + "\n" + payloadText).digest("hex");
    const result = context.doPost({ postData: { contents: JSON.stringify({
      timestamp, nonce, payload: payloadText, signature
    }) } });
    return JSON.parse(result.getContent());
  }
  return { files, folders, contentId, videoId, manifestId, sha, post, props, uploadSessions,
    get patchCount() { return patchCount; } };
}

test("Drive Bridge reserves an upload idempotency key before creating a session", () => {
  const h = bridgeHarness();
  const payload = {
    action: "create_upload", folder_id: h.folders.waiting, name: "paket-123.mp4",
    size: 123, mime_type: "video/mp4", sha256: h.sha, md5: "md5-video", idempotency_key: "b".repeat(64)
  };
  const first = h.post(payload);
  assert.equal(first.ok, true);
  assert.equal(first.result.upload_url, "https://upload.example/session");
  assert.equal(h.uploadSessions.length, 1);
  assert.equal(h.uploadSessions[0].appProperties.kvp_idempotency_key, "b".repeat(64));
  assert.equal(h.uploadSessions[0].appProperties.kvp_sha256, h.sha);
  const retry = h.post(payload);
  assert.equal(retry.ok, false);
  assert.match(retry.error, /masih pending/);
  assert.equal(h.uploadSessions.length, 1);
});

test("Drive Bridge clears the pending reservation only after verified upload completion", () => {
  const h = bridgeHarness();
  const key = "f".repeat(64);
  const pendingKey = "KVP_UPLOAD_PENDING_" + key;
  const payload = {
    action: "create_upload", folder_id: h.folders.waiting, name: "paket-123.mp4",
    size: 123, mime_type: "video/mp4", sha256: h.sha, md5: "md5-video", idempotency_key: key
  };
  assert.equal(h.post(payload).ok, true);
  assert.ok(h.props[pendingKey]);
  h.files["completed-upload"] = {
    id: "completed-upload", name: "paket-123.mp4", mimeType: "video/mp4",
    parents: [h.folders.waiting], md5Checksum: "md5-complete", size: "123",
    trashed: false,
    appProperties: { kvp_idempotency_key: key, kvp_sha256: h.sha, kvp_md5: "md5-existing" }
  };
  const completed = h.post({
    action: "complete_upload", idempotency_key: key,
    sha256: h.sha, md5: "md5-complete", file_id: "completed-upload"
  });
  assert.equal(completed.ok, true);
  assert.equal(completed.result.completed, true);
  assert.equal(h.props[pendingKey], undefined);
  const retry = h.post(payload);
  assert.equal(retry.ok, true);
  assert.equal(retry.result.existing_file.id, "completed-upload");
});

test("Drive Bridge reuses an existing matching upload by idempotency key", () => {
  const h = bridgeHarness();
  const key = "c".repeat(64);
  h.files["already-uploaded"] = {
    id: "already-uploaded", name: "paket-123.mp4", mimeType: "video/mp4",
    parents: [h.folders.waiting], md5Checksum: "md5-existing", size: "123",
    trashed: false,
    appProperties: { kvp_idempotency_key: key, kvp_sha256: h.sha, kvp_md5: "md5-complete" }
  };
  const result = h.post({
    action: "create_upload", folder_id: h.folders.waiting, name: "paket-123.mp4",
    size: 123, mime_type: "video/mp4", sha256: h.sha, md5: "md5-video", idempotency_key: key
  });
  assert.equal(result.ok, true);
  assert.deepEqual(result.result.existing_file, {
    id: "already-uploaded", md5Checksum: "md5-existing"
  });
  assert.equal(h.uploadSessions.length, 0);
});

test("Drive Bridge rejects an existing upload whose content identity conflicts", () => {
  const h = bridgeHarness();
  const key = "d".repeat(64);
  h.files["conflicting-upload"] = {
    id: "conflicting-upload", name: "paket-123.mp4", mimeType: "video/mp4",
    parents: [h.folders.waiting], md5Checksum: "md5-existing", size: "123",
    trashed: false,
    appProperties: { kvp_idempotency_key: key, kvp_sha256: "e".repeat(64), kvp_md5: "md5-existing" }
  };
  const result = h.post({
    action: "create_upload", folder_id: h.folders.waiting, name: "paket-123.mp4",
    size: 123, mime_type: "video/mp4", sha256: h.sha, md5: "md5-video", idempotency_key: key
  });
  assert.equal(result.ok, false);
  assert.match(result.error, /Konflik idempotensi/);
  assert.equal(h.uploadSessions.length, 0);
});

test("Drive Bridge moves the matching video and JSON pair into Disetujui", () => {
  const h = bridgeHarness();
  const result = h.post({
    action: "approve_and_move_pair", content_id: h.contentId,
    video_file_id: h.videoId, manifest_file_id: h.manifestId, sha256: h.sha
  });
  assert.equal(result.ok, true);
  assert.equal(result.result.destination, "approved");
  assert.equal(h.files[h.videoId].parents.includes(h.folders.approved), true);
  assert.equal(h.files[h.manifestId].parents.includes(h.folders.approved), true);
  assert.equal(h.patchCount, 2);
});

test("Drive Bridge fails closed when companion JSON does not match video", () => {
  const h = bridgeHarness({ companion: {
    id: "paket-123", stage: "ceo", status: "waiting",
    video: { file_id: "other-video", sha256: "a".repeat(64), md5: "md5-video" }
  }});
  const result = h.post({
    action: "approve_and_move_pair", content_id: h.contentId,
    video_file_id: h.videoId, manifest_file_id: h.manifestId, sha256: h.sha
  });
  assert.equal(result.ok, false);
  assert.match(result.error, /JSON pendamping tidak cocok/);
  assert.deepEqual(h.files[h.videoId].parents, [h.folders.waiting]);
  assert.deepEqual(h.files[h.manifestId].parents, [h.folders.waiting]);
  assert.equal(h.patchCount, 0);
});

test("Drive Bridge safely resumes a partially moved pair", () => {
  const h = bridgeHarness();
  h.files[h.videoId].parents = [h.folders.approved];
  const result = h.post({
    action: "approve_and_move_pair", content_id: h.contentId,
    video_file_id: h.videoId, manifest_file_id: h.manifestId, sha256: h.sha
  });
  assert.equal(result.ok, true);
  assert.equal(result.result.video_moved, false);
  assert.equal(result.result.manifest_moved, true);
  assert.equal(h.patchCount, 1);
});

test("Drive Bridge treats a repeated approval move as idempotent", () => {
  const h = bridgeHarness();
  const payload = {
    action: "approve_and_move_pair", content_id: h.contentId,
    video_file_id: h.videoId, manifest_file_id: h.manifestId, sha256: h.sha
  };
  assert.equal(h.post(payload).ok, true);
  const result = h.post(payload);
  assert.equal(result.ok, true);
  assert.equal(result.result.already_moved, true);
  assert.equal(h.patchCount, 2);
});

test("Drive Bridge rejects replayed signed requests", () => {
  const h = bridgeHarness();
  const payload = {
    action: "approve_and_move_pair", content_id: h.contentId,
    video_file_id: h.videoId, manifest_file_id: h.manifestId, sha256: h.sha
  };
  const nonce = "1".repeat(32);
  assert.equal(h.post(payload, nonce).ok, true);
  const replay = h.post(payload, nonce);
  assert.equal(replay.ok, false);
  assert.match(replay.error, /replay/);
});

test("Drive Bridge approval uses the dedicated approval secret", () => {
  const h = bridgeHarness();
  const payload = { action: "approve_and_move_pair", content_id: h.contentId,
    video_file_id: h.videoId, manifest_file_id: h.manifestId, sha256: h.sha };
  const generalSecretSignature = h.post(payload, undefined, h.props.DRIVE_BRIDGE_SECRET);
  assert.equal(generalSecretSignature.ok, false);
  assert.match(generalSecretSignature.error, /Signature tidak valid/);
  assert.equal(h.patchCount, 0);
  assert.equal(h.post(payload).ok, true);
});

test("Drive Bridge rejects approval when its dedicated secret is missing", () => {
  const h = bridgeHarness({ props: { DRIVE_BRIDGE_APPROVAL_SECRET: undefined } });
  const payload = { action: "approve_and_move_pair", content_id: h.contentId,
    video_file_id: h.videoId, manifest_file_id: h.manifestId, sha256: h.sha };
  const result = h.post(payload);
  assert.equal(result.ok, false);
  assert.match(result.error, /DRIVE_BRIDGE_APPROVAL_SECRET/);
  assert.equal(h.patchCount, 0);
});

test("Drive Bridge rejects an approval secret shorter than 32 bytes", () => {
  const h = bridgeHarness({ props: { DRIVE_BRIDGE_APPROVAL_SECRET: "short-secret" } });
  const payload = { action: "approve_and_move_pair", content_id: h.contentId,
    video_file_id: h.videoId, manifest_file_id: h.manifestId, sha256: h.sha };
  const result = h.post(payload);
  assert.equal(result.ok, false);
  assert.match(result.error, /minimal 32 byte/);
  assert.equal(h.patchCount, 0);
});

test("Drive Bridge health folder inspection continues to use the general secret", () => {
  const h = bridgeHarness();
  const payload = { action: "folder_info", folder_id: h.folders.waiting };
  const wrongKey = h.post(payload, undefined, h.props.DRIVE_BRIDGE_APPROVAL_SECRET);
  assert.equal(wrongKey.ok, false);
  assert.match(wrongKey.error, /Signature tidak valid/);
  const normal = h.post(payload);
  assert.equal(normal.ok, true);
  assert.equal(normal.result.mimeType, "application/vnd.google-apps.folder");
});
