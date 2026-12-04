const STAGES = [["manajer","Koordinasi produksi"],["peneliti","Riset topik"],["penulis","Penulisan naskah"],["penjaga","Pemeriksaan fakta & keamanan"],["sutradara","Perancangan visual"],["lisensi","Pemeriksaan lisensi"],["pengisi_suara","Pengisian suara"],["editor","Penyuntingan video"],["arsip","Pengarsipan & pemeriksaan"],["ceo","Persetujuan editorial"],["publisher","Publikasi"],["analis","Analisis performa"]];
const STATES = new Set(["working","idle","waiting","error"]);
const VIDEO_STATE = {ok:"working",waiting:"waiting",error:"error",approved:"working",rejected:"waiting",scheduled:"idle",published:"idle",unknown:"unknown"};
const LABELS = {working:"Sedang bekerja",idle:"Siaga",waiting:"Menunggu tahap berikutnya",error:"Perlu perhatian",unknown:"Belum ada data"};
const safeInt = n => Number.isSafeInteger(n) && n >= 0 ? n : 0;

export function projectPublicOfficeSnapshot(snapshot, now = Date.now()) {
  if (!snapshot || ![2,3].includes(snapshot.schema_version) ||
      (snapshot.schema_version === 2 && !Array.isArray(snapshot.videos)) ||
      !snapshot.agents || typeof snapshot.agents !== "object" || Array.isArray(snapshot.agents)) throw new Error("INVALID_PUBLIC_OFFICE_SNAPSHOT");
  const updated = Date.parse(snapshot.updated_at || "");
  const age = Number.isFinite(updated) ? Math.max(0, now-updated) : null;
  const freshness = age === null ? "unavailable" : age <= 300000 ? "live" : age <= 7200000 ? "delayed" : "stale";
  const videos = Array.isArray(snapshot.videos) ? snapshot.videos.filter(v => v && typeof v === "object") : [];
  const activities = STAGES.map(([id,label]) => {
    const agent = snapshot.agents[id];
    let state = agent && STATES.has(agent.state) ? agent.state : null;
    if (!state) {
      const relevant = videos.filter(v => v.stage === id).sort((a,b) => Date.parse(b.updated_at || "")-Date.parse(a.updated_at || ""));
      if (relevant.length) state = VIDEO_STATE[relevant[0].status] || "unknown";
    }
    state = state || "unknown";
    return {id,label,state,state_label:LABELS[state] || LABELS.unknown};
  });
  const agentStates = Object.values(snapshot.agents).map(a => a && STATES.has(a.state) ? a.state : "unknown");
  const waiting = Math.max(safeInt(snapshot.summary?.waiting_total),agentStates.filter(s=>s==="waiting").length);
  const published = videos.filter(v=>v.status==="published").length;
  const attention = videos.filter(v=>v.status==="error").length+agentStates.filter(s=>s==="error").length;
  const active = snapshot.schema_version===3 ? agentStates.filter(s=>s==="working").length : videos.filter(v=>["ok","waiting","approved"].includes(v.status)).length;
  return {schema_version:1,updated_at:Number.isFinite(updated)?new Date(updated).toISOString():null,freshness,age_seconds:age===null?null:Math.floor(age/1000),summary:{active_work_items:active,waiting_review:waiting,published_items_in_snapshot:published,items_needing_attention:attention},activities};
}
const HEADERS = {"Content-Type":"application/json; charset=utf-8","Cache-Control":"no-store, max-age=0","X-Content-Type-Options":"nosniff","X-Frame-Options":"DENY","Referrer-Policy":"no-referrer","X-Robots-Tag":"noindex, nofollow"};
export async function handlePublicOfficeRead(request,env,now=Date.now()) {
  if (request.method!=="GET") return new Response(JSON.stringify({error:"METHOD_NOT_ALLOWED"}),{status:405,headers:{...HEADERS,Allow:"GET"}});
  if (!env?.PUBLIC_OFFICE_STATE || typeof env.PUBLIC_OFFICE_STATE.get!=="function") return new Response(JSON.stringify({error:"PUBLIC_ACTIVITY_UNAVAILABLE"}),{status:503,headers:HEADERS});
  try {
    const raw=await env.PUBLIC_OFFICE_STATE.get("live-state.json");
    if (typeof raw!=="string" || !raw) throw new Error("SNAPSHOT_MISSING");
    return new Response(JSON.stringify(projectPublicOfficeSnapshot(JSON.parse(raw),now)),{status:200,headers:HEADERS});
  } catch { return new Response(JSON.stringify({error:"PUBLIC_ACTIVITY_UNAVAILABLE"}),{status:503,headers:HEADERS}); }
}
