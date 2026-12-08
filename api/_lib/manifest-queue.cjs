const fs = require("node:fs");
const path = require("node:path");

const PUBLIC_FIELDS = ["id", "title", "stage", "status", "note", "updated_at", "url"];
const VALID_STAGES = new Set([
  "manajer", "peneliti", "penulis", "penjaga", "sutradara", "lisensi",
  "pengisi_suara", "editor", "arsip", "ceo", "publisher", "analis"
]);
const VALID_STATUSES = new Set([
  "ok", "waiting", "error", "approved", "rejected", "scheduled", "published", "unknown"
]);

/**
 * Replace the possibly stale video projection in status.json with the
 * current repository manifests. Only display-safe fields leave this module.
 * Missing, duplicate, or malformed manifests fail closed instead of silently
 * showing an obsolete approval queue.
 */
function projectManifestQueue(snapshot, repositoryRoot = process.cwd()) {
  if (!snapshot || typeof snapshot !== "object" || Array.isArray(snapshot)) {
    throw new Error("Snapshot status tidak valid");
  }

  const directory = path.join(repositoryRoot, "state", "manifests");
  const names = fs.readdirSync(directory)
    .filter((name) => /^[A-Za-z0-9][A-Za-z0-9_-]{0,119}\.json$/.test(name))
    .sort();
  const seen = new Set();
  const active = [];

  for (const name of names) {
    const manifest = JSON.parse(fs.readFileSync(path.join(directory, name), "utf8"));
    if (!manifest || typeof manifest !== "object" || Array.isArray(manifest)) {
      throw new Error("Manifes tidak valid: " + name);
    }
    if (manifest.archived === true) continue;
    if (typeof manifest.id !== "string" || !manifest.id.trim() ||
        typeof manifest.title !== "string" || !manifest.title.trim() ||
        !VALID_STAGES.has(manifest.stage) || !VALID_STATUSES.has(manifest.status)) {
      throw new Error("Identitas/status manifes tidak valid: " + name);
    }
    if (seen.has(manifest.id)) throw new Error("ID manifes ganda: " + manifest.id);
    seen.add(manifest.id);
    const video = {};
    for (const field of PUBLIC_FIELDS) {
      if (manifest[field] !== undefined && manifest[field] !== null) {
        video[field] = manifest[field];
      }
    }
    active.push(video);
  }

  active.sort((a, b) => {
    const waiting = Number(b.status === "waiting") - Number(a.status === "waiting");
    if (waiting) return waiting;
    return Date.parse(b.updated_at || "") - Date.parse(a.updated_at || "");
  });

  const waitingTotal = active.filter((video) =>
    video.status === "waiting" && video.stage === "ceo"
  ).length;
  const result = {
    ...snapshot,
    summary: { ...(snapshot.summary || {}), waiting_total: waitingTotal },
    videos: active.slice(0, 24),
    agents: { ...(snapshot.agents || {}) }
  };
  for (const id of ["arsip", "ceo"]) {
    result.agents[id] = { ...(result.agents[id] || {}), note: waitingTotal + " video menunggu review" };
  }
  return result;
}

module.exports = projectManifestQueue;
