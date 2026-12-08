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
  const md5 = "b".repeat(32);
  const files = {
    [videoId]: {
      id: videoId, name: contentId + ".mp4", mimeType: "video/mp4",
      parents: [folders.waiting], md5Checksum: md5, size: "123", trashed: false
    },
    [manifestId]: {
      id: manifestId, name: contentId + ".json", mimeType: "application/json",
      parents: [folders.waiting], md5Checksum: "md5-json", size: "321", trashed: false
    }
  };
  const companion = {
    id: contentId, stage: "ceo", status: "waiting",
    video: { file_id: videoId, sha256: sha, md5 }
  };
  let patchCount = 0;
  const uploadSessions = [];
  const fetchUrls = [];
  const probeOptions = [];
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
    PropertiesService: { getScriptProperties: () => ({ getKeys: () => Object.keys(props), getProperty: key => props[key] || null, setProperty: (key, value) => { props[key] = String(value); }, deleteProperty: key => { delete props[key]; } }) },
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
        fetchUrls.push(rawUrl);
        const url = new URL(rawUrl);
        if (rawUrl.startsWith("https://www.googleapis.com/upload/drive/v3/files?upload_id=test")) {
          probeOptions.push(options);
          const status = overrides.sessionProbeStatus === undefined ? 308 : overrides.sessionProbeStatus;
          const headers = status === 308 && overrides.sessionRange
            ? { Range: overrides.sessionRange } : {};
          return response(status, "", headers);
        }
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
          if (overrides.uploadSessionResponse) {
            return response(overrides.uploadSessionResponse.status,
              overrides.uploadSessionResponse.body || "", {});
          }
          return response(200, "", { Location: "https://www.googleapis.com/upload/drive/v3/files?upload_id=test" });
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
  return { files, folders, contentId, videoId, manifestId, sha, md5, post, props, uploadSessions, fetchUrls, probeOptions,
    get patchCount() { return patchCount; } };
}

test("Drive Bridge reports safe Google API 403 diagnostics and releases rejected reservation", () => {
  const h = bridgeHarness({ uploadSessionResponse: {
    status: 403,
    body: JSON.stringify({ error: { code: 403, status: "PERMISSION_DENIED",
      message: "The caller does not have permission",
      errors: [{ reason: "insufficientPermissions" }] } })
  }});
  const key = "c".repeat(64);
  const pendingKey = "KVP_UPLOAD_PENDING_" + key;
  const result = h.post({ action: "create_upload", folder_id: h.folders.waiting,
    name: "rejected.mp4", size: 123, mime_type: "video/mp4",
    sha256: h.sha, md5: h.md5, idempotency_key: key });
  assert.equal(result.ok, false);
  assert.match(result.error, /HTTP 403/);
  assert.match(result.error, /insufficientPermissions/);
  assert.match(result.error, /PERMISSION_DENIED/);
  assert.equal(h.props[pendingKey], undefined);
  assert.equal(h.uploadSessions.length, 1);
});

test("Drive Bridge retains reservation on ambiguous Google API 5xx response", () => {
  const h = bridgeHarness({ uploadSessionResponse: {
    status: 503, body: JSON.stringify({ error: { message: "temporary outage" } })
  }});
  const key = "d".repeat(64);
  const pendingKey = "KVP_UPLOAD_PENDING_" + key;
  const result = h.post({ action: "create_upload", folder_id: h.folders.waiting,
    name: "uncertain.mp4", size: 123, mime_type: "video/mp4",
    sha256: h.sha, md5: h.md5, idempotency_key: key });
  assert.equal(result.ok, false);
  assert.match(result.error, /HTTP 503/);
  assert.ok(h.props[pendingKey]);
});

test("Drive Bridge reserves an upload idempotency key before creating a session", () => {
  const h = bridgeHarness();
  const payload = {
    action: "create_upload", folder_id: h.folders.waiting, name: "paket-123.mp4",
    size: 123, mime_type: "video/mp4", sha256: h.sha, md5: h.md5, idempotency_key: "b".repeat(64)
  };
  const first = h.post(payload);
  assert.equal(first.ok, true);
  assert.equal(first.result.upload_url, "https://www.googleapis.com/upload/drive/v3/files?upload_id=test");
  assert.equal(h.uploadSessions.length, 1);
  assert.equal(h.uploadSessions[0].appProperties.kvp_idempotency_key, "b".repeat(64));
  assert.equal(h.uploadSessions[0].appProperties.kvp_sha256, h.sha);
  const retry = h.post(payload);
  assert.equal(retry.ok, false);
  assert.match(retry.error, /masih pending/);
  assert.equal(h.uploadSessions.length, 1);
});

test("Drive Bridge refuses to commit a receipt without a pending reservation", () => {
  const h = bridgeHarness();
  const key = "9".repeat(64);
  h.files["unreserved-file"] = {
    id: "unreserved-file", name: "paket-123.mp4", mimeType: "video/mp4",
    parents: [h.folders.waiting], md5Checksum: h.md5, size: "123", trashed: false,
    appProperties: { kvp_idempotency_key: key, kvp_sha256: h.sha, kvp_md5: h.md5 }
  };
  const result = h.post({ action: "complete_upload", idempotency_key: key,
    sha256: h.sha, md5: h.md5, file_id: "unreserved-file" });
  assert.equal(result.ok, false);
  assert.match(result.error, /Reservasi upload tidak ditemukan/);
});

test("Drive Bridge clears the pending reservation only after verified upload completion", () => {
  const h = bridgeHarness();
  const key = "f".repeat(64);
  const pendingKey = "KVP_UPLOAD_PENDING_" + key;
  const payload = {
    action: "create_upload", folder_id: h.folders.waiting, name: "paket-123.mp4",
    size: 123, mime_type: "video/mp4", sha256: h.sha, md5: h.md5, idempotency_key: key
  };
  assert.equal(h.post(payload).ok, true);
  assert.ok(h.props[pendingKey]);
  h.files["completed-upload"] = {
    id: "completed-upload", name: "paket-123.mp4", mimeType: "video/mp4",
    parents: [h.folders.waiting], md5Checksum: h.md5, size: "123",
    trashed: false,
    appProperties: { kvp_idempotency_key: key, kvp_sha256: h.sha, kvp_md5: h.md5 }
  };
  const completed = h.post({
    action: "complete_upload", idempotency_key: key,
    sha256: h.sha, md5: h.md5, file_id: "completed-upload"
  });
  assert.equal(completed.ok, true);
  assert.equal(completed.result.completed, true);
  assert.equal(h.props[pendingKey], undefined);
  assert.equal(h.props["KVP_UPLOAD_SESSION_" + key], undefined);
  const retry = h.post(payload);
  assert.equal(retry.ok, true);
  assert.equal(retry.result.existing_file.id, "completed-upload");
});

test("Drive Bridge reuses an existing matching upload by idempotency key", () => {
  const h = bridgeHarness();
  const key = "c".repeat(64);
  h.props["KVP_UPLOAD_PENDING_" + key] = JSON.stringify({ name: "paket-123.mp4",
    size: 123, mime_type: "video/mp4", sha256: h.sha, md5: h.md5 });
  h.props["KVP_UPLOAD_SESSION_" + key] = JSON.stringify({
    url: "https://www.googleapis.com/upload/drive/v3/files?upload_id=test", created_at: "2026-12-04T00:00:00.000Z"
  });
  h.files["already-uploaded"] = {
    id: "already-uploaded", name: "paket-123.mp4", mimeType: "video/mp4",
    parents: [h.folders.waiting], md5Checksum: h.md5, size: "123",
    trashed: false,
    appProperties: { kvp_idempotency_key: key, kvp_sha256: h.sha, kvp_md5: h.md5 }
  };
  const result = h.post({
    action: "create_upload", folder_id: h.folders.waiting, name: "paket-123.mp4",
    size: 123, mime_type: "video/mp4", sha256: h.sha, md5: h.md5, idempotency_key: key
  });
  assert.equal(result.ok, true);
  assert.deepEqual(result.result.existing_file, {
    id: "already-uploaded", md5Checksum: h.md5
  });
  assert.equal(h.uploadSessions.length, 0);
  assert.equal(h.props["KVP_UPLOAD_PENDING_" + key], undefined);
  assert.equal(h.props["KVP_UPLOAD_SESSION_" + key], undefined);
});

test("Drive Bridge rejects an existing upload whose content identity conflicts", () => {
  const h = bridgeHarness();
  const key = "d".repeat(64);
  h.files["conflicting-upload"] = {
    id: "conflicting-upload", name: "paket-123.mp4", mimeType: "video/mp4",
    parents: [h.folders.waiting], md5Checksum: h.md5, size: "123",
    trashed: false,
    appProperties: { kvp_idempotency_key: key, kvp_sha256: "e".repeat(64), kvp_md5: h.md5 }
  };
  const result = h.post({
    action: "create_upload", folder_id: h.folders.waiting, name: "paket-123.mp4",
    size: 123, mime_type: "video/mp4", sha256: h.sha, md5: h.md5, idempotency_key: key
  });
  assert.equal(result.ok, false);
  assert.match(result.error, /Konflik idempotensi/);
  assert.equal(h.uploadSessions.length, 0);
});

test("Drive Bridge read-only inspection reports a pending reservation without changing it", () => {
  const h = bridgeHarness();
  const key = "9".repeat(64);
  const pendingKey = "KVP_UPLOAD_PENDING_" + key;
  const created = h.post({ action: "create_upload", folder_id: h.folders.waiting,
    name: "pending.mp4", size: 123, mime_type: "video/mp4",
    sha256: h.sha, md5: h.md5, idempotency_key: key });
  assert.equal(created.ok, true);
  const reservationBefore = h.props[pendingKey];
  const sessionsBefore = h.uploadSessions.length;
  const result = h.post({ action: "inspect_upload", idempotency_key: key });
  assert.equal(result.ok, true);
  assert.equal(result.result.status, "pending_no_completed_file_session_unknown");
  assert.equal(result.result.reservation_present, true);
  assert.equal(result.result.session_state, "active");
  assert.equal(result.result.next_offset, 0);
  assert.equal(JSON.stringify(result).includes("https://www.googleapis.com/upload/drive/v3/files?upload_id=test"), false);
  assert.equal(h.props[pendingKey], reservationBefore);
  assert.equal(h.uploadSessions.length, sessionsBefore);
});


test("Drive Bridge refuses non-Google session URLs before sending OAuth bearer token", () => {
  const h = bridgeHarness();
  const key = "a".repeat(64);
  h.post({ action: "create_upload", folder_id: h.folders.waiting, name: "unsafe.mp4",
    size: 123, mime_type: "video/mp4", sha256: h.sha, md5: h.md5, idempotency_key: key });
  h.props["KVP_UPLOAD_SESSION_" + key] = JSON.stringify({
    url: "https://attacker.example/collect?token=please"
  });
  const before = h.fetchUrls.length;
  const inspect = h.post({ action: "inspect_upload", idempotency_key: key });
  assert.equal(inspect.ok, true);
  assert.equal(inspect.result.session_state, "unknown");
  // Inspection may still query Drive for matching completed files, but must
  // not fetch the untrusted session URL or attach the OAuth bearer token to it.
  assert.equal(h.fetchUrls.length, before + 1);
  assert.equal(h.fetchUrls.some(url => url.startsWith("https://attacker.example/")), false);
  const resume = h.post({ action: "resume_upload", idempotency_key: key });
  assert.equal(resume.ok, false);
  assert.equal(JSON.stringify(resume).includes("attacker.example"), false);
  assert.equal(h.fetchUrls.length, before + 1);
  assert.ok(h.props["KVP_UPLOAD_PENDING_" + key]);
});

test("Drive Bridge accepts only the canonical Google Drive resumable endpoint", () => {
  const h = bridgeHarness();
  const key = "e".repeat(64);
  h.post({ action: "create_upload", folder_id: h.folders.waiting, name: "safe.mp4",
    size: 123, mime_type: "video/mp4", sha256: h.sha, md5: h.md5, idempotency_key: key });
  const result = h.post({ action: "resume_upload", idempotency_key: key });
  assert.equal(result.ok, true);
  assert.match(result.result.upload_url, /^https:\/\/www\.googleapis\.com\/upload\/drive\/v3\/files\?/);
});

test("Drive Bridge releases resumable URL only for a positively active session", () => {
  const h = bridgeHarness({ sessionRange: "bytes=0-65535" });
  const key = "4".repeat(64);
  h.post({ action: "create_upload", folder_id: h.folders.waiting, name: "resume.mp4",
    size: 123456, mime_type: "video/mp4", sha256: h.sha, md5: h.md5, idempotency_key: key });
  const result = h.post({ action: "resume_upload", idempotency_key: key });
  assert.equal(result.ok, true);
  assert.equal(result.result.status, "active");
  assert.equal(result.result.upload_url, "https://www.googleapis.com/upload/drive/v3/files?upload_id=test");
  assert.equal(result.result.next_offset, 65536);
  assert.equal(result.result.size, 123456);
  assert.equal(h.probeOptions.at(-1).followRedirects, false);
});

test("Drive Bridge fails closed on malformed or out-of-range 308 Range acknowledgements", () => {
  for (const sessionRange of ["bytes=1-65535", "bytes=0-not-a-number", "bytes=0-123455"]) {
    const h = bridgeHarness({ sessionRange });
    const key = (sessionRange.length.toString(16)).repeat(64).slice(0, 64);
    h.post({ action: "create_upload", folder_id: h.folders.waiting, name: "range.mp4",
      size: 123456, mime_type: "video/mp4", sha256: h.sha, md5: h.md5, idempotency_key: key });
    const inspected = h.post({ action: "inspect_upload", idempotency_key: key });
    assert.equal(inspected.ok, true);
    assert.equal(inspected.result.session_state, "unknown");
    assert.equal(inspected.result.next_offset, null);
    const resumed = h.post({ action: "resume_upload", idempotency_key: key });
    assert.equal(resumed.ok, false);
    assert.equal(JSON.stringify(resumed).includes("upload_id=test"), false);
    assert.ok(h.props["KVP_UPLOAD_PENDING_" + key]);
  }
});

test("Drive Bridge never releases resumable URL for expired or unknown sessions", () => {
  for (const sessionProbeStatus of [404, 500]) {
    const h = bridgeHarness({ sessionProbeStatus });
    const key = (sessionProbeStatus === 404 ? "2" : "3").repeat(64);
    h.post({ action: "create_upload", folder_id: h.folders.waiting, name: "resume.mp4",
      size: 123456, mime_type: "video/mp4", sha256: h.sha, md5: h.md5, idempotency_key: key });
    const result = h.post({ action: "resume_upload", idempotency_key: key });
    assert.equal(result.ok, false);
    assert.equal(JSON.stringify(result).includes("https://www.googleapis.com/upload/drive/v3/files?upload_id=test"), false);
    assert.ok(h.props["KVP_UPLOAD_PENDING_" + key]);
  }
});

test("Drive Bridge reports resumable session offset without exposing the session URL", () => {
  const h = bridgeHarness({ sessionRange: "bytes=0-65535" });
  const key = "6".repeat(64);
  const created = h.post({ action: "create_upload", folder_id: h.folders.waiting,
    name: "offset.mp4", size: 123456, mime_type: "video/mp4",
    sha256: h.sha, md5: h.md5, idempotency_key: key });
  assert.equal(created.ok, true);
  const result = h.post({ action: "inspect_upload", idempotency_key: key });
  assert.equal(result.ok, true);
  assert.equal(result.result.session_state, "active");
  assert.equal(result.result.next_offset, 65536);
  assert.equal(JSON.stringify(result).includes("https://www.googleapis.com/upload/drive/v3/files?upload_id=test"), false);
  assert.ok(h.props["KVP_UPLOAD_SESSION_" + key]);
});

test("Drive Bridge marks an expired resumable session without deleting its reservation", () => {
  const h = bridgeHarness({ sessionProbeStatus: 404 });
  const key = "5".repeat(64);
  const pendingKey = "KVP_UPLOAD_PENDING_" + key;
  const created = h.post({ action: "create_upload", folder_id: h.folders.waiting,
    name: "expired.mp4", size: 123, mime_type: "video/mp4",
    sha256: h.sha, md5: h.md5, idempotency_key: key });
  assert.equal(created.ok, true);
  const reservationBefore = h.props[pendingKey];
  const result = h.post({ action: "inspect_upload", idempotency_key: key });
  assert.equal(result.ok, true);
  assert.equal(result.result.session_state, "expired");
  assert.equal(h.props[pendingKey], reservationBefore);
  assert.ok(h.props["KVP_UPLOAD_SESSION_" + key]);
});

test("Drive Bridge inspection verifies completed file metadata and leaves reservation intact", () => {
  const h = bridgeHarness();
  const key = "8".repeat(64);
  const pendingKey = "KVP_UPLOAD_PENDING_" + key;
  h.props[pendingKey] = JSON.stringify({ name: "paket-123.mp4", size: 123,
    mime_type: "video/mp4", sha256: h.sha, md5: h.md5, created_at: "2026-12-04T00:00:00.000Z" });
  h.files["verified-file"] = { id: "verified-file", name: "paket-123.mp4",
    mimeType: "video/mp4", parents: [h.folders.waiting], md5Checksum: h.md5,
    size: "123", trashed: false,
    appProperties: { kvp_idempotency_key: key, kvp_sha256: h.sha, kvp_md5: h.md5 } };
  const before = h.props[pendingKey];
  const result = h.post({ action: "inspect_upload", idempotency_key: key });
  assert.equal(result.ok, true);
  assert.equal(result.result.status, "verified_completed_pending");
  assert.equal(result.result.matching_file_count, 1);
  assert.equal(result.result.matching_files[0].id, "verified-file");
  assert.equal(h.props[pendingKey], before);
});

test("Drive Bridge inspection flags duplicate matching files as conflict", () => {
  const h = bridgeHarness();
  const key = "7".repeat(64);
  h.props["KVP_UPLOAD_PENDING_" + key] = JSON.stringify({ name: "paket-123.mp4",
    size: 123, mime_type: "video/mp4", sha256: h.sha, md5: h.md5 });
  for (const id of ["duplicate-a", "duplicate-b"]) h.files[id] = {
    id, name: "paket-123.mp4", mimeType: "video/mp4", parents: [h.folders.waiting],
    md5Checksum: h.md5, size: "123", trashed: false,
    appProperties: { kvp_idempotency_key: key, kvp_sha256: h.sha, kvp_md5: h.md5 }
  };
  const result = h.post({ action: "inspect_upload", idempotency_key: key });
  assert.equal(result.ok, true);
  assert.equal(result.result.status, "duplicate_conflict");
  assert.equal(result.result.matching_file_count, 2);
  assert.equal(h.props["KVP_UPLOAD_PENDING_" + key] !== undefined, true);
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
    video: { file_id: "other-video", sha256: "a".repeat(64), md5: "b".repeat(32) }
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


test("Drive Bridge filename reconciliation returns status only and does not expose Drive identifiers", () => {
  const h = bridgeHarness();
  const key = "9".repeat(64);
  const pendingKey = "KVP_UPLOAD_PENDING_" + key;
  h.props[pendingKey] = JSON.stringify({ name: "20261208-90c23a46.mp4",
    size: 123, mime_type: "video/mp4", sha256: h.sha, md5: h.md5,
    created_at: "2026-12-08T00:00:00.000Z" });
  h.props["KVP_UPLOAD_SESSION_" + key] = JSON.stringify({
    url: "https://www.googleapis.com/upload/drive/v3/files?upload_id=test"
  });
  h.files["sensitive-drive-id"] = {
    id: "sensitive-drive-id", name: "20261208-90c23a46.mp4", mimeType: "video/mp4",
    parents: [h.folders.waiting], md5Checksum: h.md5, size: "123", trashed: false,
    appProperties: { kvp_idempotency_key: key, kvp_sha256: h.sha, kvp_md5: h.md5 }
  };
  const before = h.props[pendingKey];
  const result = h.post({ action: "inspect_upload_by_name", name: "20261208-90c23a46.mp4" });
  assert.equal(result.ok, true);
  assert.equal(result.result.status, "verified_completed_pending");
  assert.equal(result.result.reservation_present, true);
  assert.equal(result.result.matching_file_count, 1);
  assert.equal(result.result.session_state, "active");
  assert.equal(JSON.stringify(result).includes("sensitive-drive-id"), false);
  assert.equal(JSON.stringify(result).includes(key), false);
  assert.equal(JSON.stringify(result).includes(h.sha), false);
  assert.equal(JSON.stringify(result).includes(h.md5), false);
  assert.equal(JSON.stringify(result).includes("upload_id=test"), false);
  assert.equal(h.props[pendingKey], before);
});

test("Drive Bridge filename reconciliation reports ambiguous reservations without inspecting either", () => {
  const h = bridgeHarness();
  for (const key of ["a", "b"]) {
    const id = key.repeat(64);
    h.props["KVP_UPLOAD_PENDING_" + id] = JSON.stringify({
      name: "duplicate-name.mp4", size: 123, mime_type: "video/mp4",
      sha256: h.sha, md5: h.md5
    });
  }
  const beforeFetches = h.fetchUrls.length;
  const result = h.post({ action: "inspect_upload_by_name", name: "duplicate-name.mp4" });
  assert.equal(result.ok, true);
  assert.equal(result.result.status, "multiple_matching_reservations");
  assert.equal(result.result.reservation_count, 2);
  assert.equal(h.fetchUrls.length, beforeFetches);
});

test("Drive Bridge filename reconciliation rejects path separators", () => {
  const h = bridgeHarness();
  const result = h.post({ action: "inspect_upload_by_name", name: "folder\\\\file.mp4" });
  assert.equal(result.ok, false);
  assert.match(result.error, /Pemeriksaan Drive gagal; detail upstream disembunyikan/);
});
