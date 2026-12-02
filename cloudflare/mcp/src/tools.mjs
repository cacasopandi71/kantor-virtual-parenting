import { projectPublicOfficeSnapshot } from "../../worker/src/public-office.mjs";

export async function readPublicOffice(env, now = Date.now()) {
  if (!env?.PUBLIC_OFFICE_STATE || typeof env.PUBLIC_OFFICE_STATE.get !== "function") {
    return { ok: false, error: "TELEMETRY_UNAVAILABLE" };
  }

  try {
    const raw = await env.PUBLIC_OFFICE_STATE.get("live-state.json");
    if (typeof raw !== "string" || !raw) return { ok: false, error: "TELEMETRY_UNAVAILABLE" };
    const snapshot = JSON.parse(raw);
    return { ok: true, data: projectPublicOfficeSnapshot(snapshot, now) };
  } catch {
    return { ok: false, error: "TELEMETRY_UNAVAILABLE" };
  }
}

export async function getPublicOfficeActivity(env, now = Date.now()) {
  const result = await readPublicOffice(env, now);
  if (!result.ok) return { status: "unavailable", message: "Data aktivitas publik belum tersedia." };
  return {
    status: "available",
    freshness: result.data.freshness,
    updated_at: result.data.updated_at,
    summary: result.data.summary,
    activities: result.data.activities
  };
}

export async function getSystemHealth(env, now = Date.now()) {
  const result = await readPublicOffice(env, now);
  if (!result.ok) {
    return {
      service: "albiruni-studio-public-telemetry",
      status: "unknown",
      data_freshness: "unavailable",
      note: "Status infrastruktur tidak dapat disimpulkan dari data telemetri publik."
    };
  }
  const status = result.data.freshness === "stale" || result.data.freshness === "unavailable"
    ? "degraded"
    : "available";
  return {
    service: "albiruni-studio-public-telemetry",
    status,
    data_freshness: result.data.freshness,
    last_updated: result.data.updated_at,
    note: "Ini hanya status ketersediaan data telemetri publik, bukan pemeriksaan seluruh infrastruktur."
  };
}

export async function getWorkflowSummary(env, now = Date.now()) {
  const result = await readPublicOffice(env, now);
  if (!result.ok) return { status: "unavailable", message: "Ringkasan workflow belum tersedia." };

  const counts = { working: 0, idle: 0, waiting: 0, error: 0, unknown: 0 };
  for (const activity of result.data.activities) {
    counts[Object.hasOwn(counts, activity.state) ? activity.state : "unknown"] += 1;
  }
  return {
    status: "available",
    freshness: result.data.freshness,
    updated_at: result.data.updated_at,
    totals: result.data.summary,
    role_state_counts: counts
  };
}
