import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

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

function project(snapshot, now = Date.now()) {
  if (!snapshot || snapshot.schema_version !== 2 || !Array.isArray(snapshot.videos) ||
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
      const relevant = snapshot.videos.filter(v => v && v.stage === id)
        .sort((a,b) => Date.parse(b.updated_at || "") - Date.parse(a.updated_at || ""));
      if (relevant.length) state = VIDEO_STATE[relevant[0].status] || "unknown";
    }
    state = state || "unknown";
    return { id, label, state, state_label: LABELS[state] || LABELS.unknown };
  });

  const videos = snapshot.videos.filter(v => v && typeof v === "object");
  const waiting = safeInt(snapshot.summary?.waiting_total);
  const published = videos.filter(v => v.status === "published").length;
  const attention = videos.filter(v => v.status === "error").length;
  const active = videos.filter(v => ["ok", "waiting", "approved"].includes(v.status)).length;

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

export default function handler(req, res) {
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
    const file = fs.readFileSync(path.join(process.cwd(), "private", "status.json"), "utf8");
    const payload = project(JSON.parse(file));
    res.statusCode = 200;
    return res.end(JSON.stringify(payload));
  } catch {
    res.statusCode = 503;
    return res.end(JSON.stringify({ error: "PUBLIC_ACTIVITY_UNAVAILABLE" }));
  }
}
