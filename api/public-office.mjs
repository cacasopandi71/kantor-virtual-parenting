import { get } from "@vercel/blob";
import fs from "node:fs";
import path from "node:path";

const STAGES = [
  ["manajer", "Koordinasi produksi"],
  ["peneliti", "Riset topik"],
  ["penulis", "Penulisan naskah"],
  ["penjaga", "Pemeriksaan fakta & keamanan"],
  ["sutradara", "Perancangan visual"],
  ["lisensi", "Pemeriksaan lisensi"],
  ["pengisi_suara", "Pengisian suara"],
  ["editor", "Penyuntingan video"],
  ["arsip", "Pengarsipan & pemeriksaan"],
  ["ceo", "Persetujuan editorial"],
  ["publisher", "Publikasi"],
  ["analis", "Analisis performa"]
];
const STATES = new Set(["working", "idle", "waiting", "error"]);
const VIDEO_STATE = {
  ok: "working", waiting: "waiting", error: "error",
  approved: "working", rejected: "waiting",
  scheduled: "idle", published: "idle", unknown: "unknown"
};
const LABELS = {
  working: "Sedang bekerja", idle: "Siaga", waiting: "Menunggu tahap berikutnya",
  error: "Perlu perhatian", unknown: "Belum ada data"
};
const safeInt = n => Number.isSafeInteger(n) && n >= 0 ? n : 0;

export function project(snapshot, now = Date.now()) {
  if (!snapshot || ![2,3].includes(snapshot.schema_version) ||
      (snapshot.schema_version === 2 && !Array.isArray(snapshot.videos)) ||
      !snapshot.agents || typeof snapshot.agents !== "object") {
    throw new Error("Snapshot status tidak valid");
  }
  const updated = Date.parse(snapshot.updated_at || "");
  const age = Number.isFinite(updated) ? Math.max(0, now - updated) : null;
  const freshness = age === null ? "unavailable" : age <= 5 * 60 * 1000 ? "live" :
    age <= 2 * 60 * 60 * 1000 ? "delayed" : "stale";

  const activities = STAGES.map(([id, label]) => {
    const agent = snapshot.agents[id];
    let state = agent && STATES.has(agent.state) ? agent.state : null;
    if (!state) {
      const relevant = (Array.isArray(snapshot.videos) ? snapshot.videos : []).filter(v => v && v.stage === id)
        .sort((a,b) => Date.parse(b.updated_at || "") - Date.parse(a.updated_at || ""));
      if (relevant.length) state = VIDEO_STATE[relevant[0].status] || "unknown";
    }
    state = state || "unknown";
    return { id, label, state, state_label: LABELS[state] || LABELS.unknown };
  });

  const videos = Array.isArray(snapshot.videos) ? snapshot.videos.filter(v => v && typeof v === "object") : [];
  const agentStates = Object.values(snapshot.agents).map(a => a && STATES.has(a.state) ? a.state : "unknown");
  const waiting = Math.max(safeInt(snapshot.summary?.waiting_total), agentStates.filter(s => s === "waiting").length);
  const published = videos.filter(v => v.status === "published").length;
  const attention = videos.filter(v => v.status === "error").length + agentStates.filter(s => s === "error").length;
  const active = snapshot.schema_version === 3
    ? agentStates.filter(s => s === "working").length
    : videos.filter(v => ["ok", "waiting", "approved"].includes(v.status)).length;

  // Whitelist only. Never return titles, IDs, notes, URLs, provider quotas,
  // review links, employee identities, credentials, or approval metadata.
  return {
    schema_version: 1,
    updated_at: Number.isFinite(updated) ? new Date(updated).toISOString() : null,
    freshness,
    age_seconds: age === null ? null : Math.floor(age / 1000),
    summary: {
      active_work_items: active,
      waiting_review: waiting,
      published_items_in_snapshot: published,
      items_needing_attention: attention
    },
    activities
  };
}

const LIVE_STATE_PATH = "public-office/live-state.json";

function readBundledSnapshot() {
  const file = fs.readFileSync(path.join(process.cwd(), "private", "status.json"), "utf8");
  return JSON.parse(file);
}

/**
 * Only a genuinely missing live object may use the bundled seed snapshot.
 * Permission, network, malformed-data, and other Blob failures must remain
 * visible as an unavailable live endpoint instead of masquerading as fresh data.
 */
export async function loadSnapshot(getBlob = get, loadFallback = readBundledSnapshot) {
  try {
    const blob = await getBlob(LIVE_STATE_PATH, { access: "private" });
    if (blob === null) return loadFallback();
    if (blob?.stream) return JSON.parse(await new Response(blob.stream).text());
    throw new Error("Blob state returned no stream");
  } catch (error) {
    if (error?.status === 404 || error?.statusCode === 404 ||
        error?.code === "blob_not_found" || error?.name === "BlobNotFoundError") {
      return loadFallback();
    }
    throw error;
  }
}

export default async function handler(req, res) {
  res.setHeader("Cache-Control", "no-store, max-age=0");
  res.setHeader("Content-Type", "application/json; charset=utf-8");
  res.setHeader("X-Content-Type-Options", "nosniff");
  res.setHeader("X-Frame-Options", "DENY");
  res.setHeader("Referrer-Policy", "no-referrer");
  res.setHeader("X-Robots-Tag", "noindex, nofollow");
  if (req.method !== "GET") {
    res.statusCode = 405; res.setHeader("Allow", "GET");
    return res.end(JSON.stringify({ error: "METHOD_NOT_ALLOWED" }));
  }
  try {
    const snapshot = await loadSnapshot();
    const payload = project(snapshot);
    // Cache only the sanitized, identical-for-all-visitors public projection at Vercel edge.
    // Keep browser caching disabled; Vercel-CDN-Cache-Control takes precedence at Vercel.
    res.setHeader("Vercel-CDN-Cache-Control", "public, s-maxage=5, stale-while-revalidate=5");
    res.statusCode = 200;
    return res.end(JSON.stringify(payload));
  } catch {
    res.statusCode = 503;
    return res.end(JSON.stringify({ error: "PUBLIC_ACTIVITY_UNAVAILABLE" }));
  }
}
