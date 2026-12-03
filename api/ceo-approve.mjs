import crypto from "node:crypto";
import auth from "./_lib/auth.cjs";

const { session, securityHeaders } = auth;
const REPO = "cacasopandi71/kantor-virtual-parenting";
const API = "https://api.github.com";

function canonical(value) {
  if (Array.isArray(value)) return "[" + value.map(canonical).join(",") + "]";
  if (value && typeof value === "object") {
    return "{" + Object.keys(value).sort().map(key =>
      JSON.stringify(key) + ":" + canonical(value[key])
    ).join(",") + "}";
  }
  return JSON.stringify(value);
}
function signedApproval(event, secret) {
  return crypto.createHmac("sha256", secret).update(canonical(event)).digest("hex");
}
function validApproval(manifest, secret) {
  const a = manifest?.approval || {};
  const event = {
    content_id: manifest?.id,
    decision: a.decision,
    decided_at: a.decided_at,
    decided_by: a.decided_by,
    file_id: a.file_id,
    manifest_file_id: a.manifest_file_id,
    method: a.method,
    sha256: a.sha256
  };
  if (a.method !== "dashboard" || a.decision !== "approved" ||
      a.file_id !== manifest?.video?.file_id ||
      a.manifest_file_id !== manifest?.manifest_drive?.file_id ||
      a.sha256 !== manifest?.video?.sha256 ||
      typeof a.decided_by !== "string" || !a.decided_by ||
      typeof a.decided_at !== "string" || !Number.isFinite(Date.parse(a.decided_at)) ||
      !/^[a-f0-9]{64}$/.test(String(a.signature || ""))) return false;
  const expected = Buffer.from(signedApproval(event, secret));
  const supplied = Buffer.from(a.signature);
  return expected.length === supplied.length && crypto.timingSafeEqual(expected, supplied);
}
function send(res, status, body) {
  res.statusCode = status;
  res.setHeader("Content-Type", "application/json; charset=utf-8");
  return res.end(JSON.stringify(body));
}
function sameOrigin(req) {
  const origin = String(req.headers.origin || "");
  const host = String(req.headers["x-forwarded-host"] || req.headers.host || "").split(",")[0].trim();
  const proto = String(req.headers["x-forwarded-proto"] || "https").split(",")[0].trim();
  const site = String(req.headers["sec-fetch-site"] || "");
  if (!origin || !host || proto !== "https" || (site && site !== "same-origin" && site !== "none")) return false;
  try {
    const parsed = new URL(origin);
    return parsed.protocol === "https:" && parsed.host.toLowerCase() === host.toLowerCase();
  } catch { return false; }
}
function readBody(req) {
  const raw = typeof req.body === "string" ? req.body : JSON.stringify(req.body ?? {});
  if (Buffer.byteLength(raw, "utf8") > 2048) throw new Error("BODY_TOO_LARGE");
  const value = JSON.parse(raw);
  if (!value || typeof value !== "object" || Array.isArray(value)) throw new Error("INVALID_BODY");
  return value;
}
async function github(path, token, options = {}) {
  const response = await fetch(API + "/repos/" + REPO + "/" + path, {
    ...options,
    headers: {
      Accept: "application/vnd.github+json",
      Authorization: "Bearer " + token,
      "X-GitHub-Api-Version": "2022-11-28",
      "Content-Type": "application/json",
      ...(options.headers || {})
    }
  });
  if (!response.ok) {
    const error = new Error("GITHUB_API_ERROR");
    error.status = response.status;
    throw error;
  }
  if (response.status === 204) return null;
  return response.json();
}
async function loadManifest(id, token) {
  const result = await github(
    "contents/state/manifests/" + encodeURIComponent(id) + ".json?ref=main",
    token
  );
  if (!result?.content || !result?.sha) throw new Error("MANIFEST_NOT_FOUND");
  const content = Buffer.from(result.content.replace(/\s/g, ""), "base64").toString("utf8");
  const manifest = JSON.parse(content);
  if (manifest.id !== id) throw new Error("MANIFEST_ID_MISMATCH");
  return { manifest, sha: result.sha };
}
async function saveManifest(id, manifest, sha, token) {
  const encoded = Buffer.from(JSON.stringify(manifest, null, 2) + "\n", "utf8").toString("base64");
  return github("contents/state/manifests/" + encodeURIComponent(id) + ".json", token, {
    method: "PUT",
    body: JSON.stringify({
      message: "security: catat persetujuan CEO dari dashboard " + id,
      content: encoded,
      sha,
      branch: "main"
    })
  });
}
async function movePair(manifest, bridgeUrl, approvalBridgeSecret) {
  const p = {
    action: "approve_and_move_pair",
    content_id: manifest.id,
    video_file_id: manifest.video.file_id,
    manifest_file_id: manifest.manifest_drive.file_id,
    sha256: manifest.video.sha256
  };
  const timestamp = String(Math.floor(Date.now() / 1000));
  const nonce = crypto.randomBytes(16).toString("hex");
  const payload = canonical(p);
  const signature = crypto.createHmac("sha256", approvalBridgeSecret)
    .update(timestamp + "\n" + nonce + "\n" + payload).digest("hex");
  const response = await fetch(bridgeUrl, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ timestamp, nonce, payload, signature })
  });
  if (!response.ok) throw new Error("DRIVE_BRIDGE_HTTP_ERROR");
  const result = await response.json();
  const moved = result?.result;
  if (!result?.ok || moved?.content_id !== manifest.id ||
      moved?.video_file_id !== manifest.video.file_id ||
      moved?.manifest_file_id !== manifest.manifest_drive.file_id ||
      moved?.destination !== "approved") throw new Error("DRIVE_PAIR_MOVE_NOT_VERIFIED");
  return moved;
}
async function dispatchPublisher(id, token) {
  const response = await fetch(
    API + "/repos/" + REPO + "/actions/workflows/publisher-youtube.yml/dispatches",
    {
      method: "POST",
      headers: {
        Accept: "application/vnd.github+json",
        Authorization: "Bearer " + token,
        "X-GitHub-Api-Version": "2022-11-28",
        "Content-Type": "application/json"
      },
      body: JSON.stringify({ ref: "main", inputs: { content_id: id } })
    }
  );
  if (response.status !== 204) throw new Error("PUBLISHER_DISPATCH_FAILED");
}
export default async function handler(req, res) {
  securityHeaders(res);
  res.setHeader("Cache-Control", "no-store, private");
  if (req.method !== "POST") {
    res.setHeader("Allow", "POST");
    return send(res, 405, { error: "METHOD_NOT_ALLOWED" });
  }
  if (!sameOrigin(req)) return send(res, 403, { error: "CSRF_REJECTED" });
  // Preview environments must never move Drive files or dispatch the live Publisher.
  if (process.env.VERCEL_ENV !== "production") {
    return send(res, 403, { error: "APPROVAL_DISABLED_OUTSIDE_PRODUCTION" });
  }
  let current;
  try { current = session(req); }
  catch { return send(res, 503, { error: "AUTH_NOT_CONFIGURED" }); }
  if (!current) return send(res, 401, { error: "UNAUTHORIZED" });

  let body;
  try { body = readBody(req); }
  catch (error) {
    return send(res, 400, { error: error.message === "BODY_TOO_LARGE" ? "BODY_TOO_LARGE" : "INVALID_JSON" });
  }
  const id = typeof body.content_id === "string" ? body.content_id : "";
  if (!/^[A-Za-z0-9][A-Za-z0-9_-]{0,119}$/.test(id)) {
    return send(res, 422, { error: "INVALID_CONTENT_ID" });
  }

  const token = process.env.GITHUB_ACTIONS_TOKEN || "";
  const approvalSecret = process.env.CEO_APPROVAL_SIGNING_SECRET || "";
  const bridgeUrl = process.env.DRIVE_BRIDGE_URL || "";
  const approvalBridgeSecret = process.env.DRIVE_BRIDGE_APPROVAL_SECRET || "";
  if (!token || !approvalSecret || Buffer.byteLength(approvalSecret) < 32 ||
      !bridgeUrl.startsWith("https://script.google.com/") || Buffer.byteLength(approvalBridgeSecret) < 32) {
    return send(res, 503, { error: "APPROVAL_NOT_CONFIGURED" });
  }

  try {
    let loaded = await loadManifest(id, token);
    let manifest = loaded.manifest;

    if (manifest.status === "waiting" && manifest.stage === "ceo") {
      if (!manifest.video?.file_id || !/^[a-f0-9]{64}$/i.test(manifest.video?.sha256 || "") ||
          !manifest.manifest_drive?.file_id) return send(res, 409, { error: "CONTENT_PACKAGE_INCOMPLETE" });
      const event = {
        content_id: id,
        decision: "approved",
        decided_at: new Date().toISOString(),
        decided_by: current.email.toLowerCase(),
        file_id: manifest.video.file_id,
        manifest_file_id: manifest.manifest_drive.file_id,
        method: "dashboard",
        sha256: manifest.video.sha256.toLowerCase()
      };
      manifest = {
        ...manifest,
        stage: "publisher",
        status: "approved",
        note: "Disetujui CEO melalui dashboard; menunggu proses Publisher",
        updated_at: event.decided_at,
        approval: { ...event, signature: signedApproval(event, approvalSecret) }
      };
      try {
        await saveManifest(id, manifest, loaded.sha, token);
      } catch (error) {
        if (error.status !== 409 && error.status !== 422) throw error;
        loaded = await loadManifest(id, token);
        manifest = loaded.manifest;
      }
    }

    if (manifest.status !== "approved" || manifest.stage !== "publisher" ||
        !validApproval(manifest, approvalSecret) ||
        manifest.approval.decided_by.toLowerCase() !== current.email.toLowerCase()) {
      return send(res, 409, { error: "APPROVAL_STATE_CONFLICT" });
    }

    const moved = await movePair(manifest, bridgeUrl, approvalBridgeSecret);
    await dispatchPublisher(id, token);
    return send(res, 202, {
      accepted: true,
      content_id: id,
      status: "approved",
      drive_move: moved.already_moved ? "already_moved" : "verified",
      publisher: "dispatched"
    });
  } catch (error) {
    const status = error.status === 404 ? 404 : error.status === 409 ? 409 : 503;
    const code = error.message === "MANIFEST_NOT_FOUND" ? "CONTENT_NOT_FOUND" :
      error.message === "GITHUB_API_ERROR" ? "GITHUB_UNAVAILABLE" :
      error.message === "PUBLISHER_DISPATCH_FAILED" ? "PUBLISHER_DISPATCH_UNAVAILABLE" :
      error.message === "DRIVE_PAIR_MOVE_NOT_VERIFIED" ? "DRIVE_MOVE_NOT_VERIFIED" :
      error.message === "DRIVE_BRIDGE_HTTP_ERROR" ? "DRIVE_BRIDGE_UNAVAILABLE" :
      "APPROVAL_PROCESS_FAILED";
    return send(res, status, { error: code });
  }
}
