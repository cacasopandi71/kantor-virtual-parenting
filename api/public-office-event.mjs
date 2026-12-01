import { get, put } from "@vercel/blob";
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
const PATH = "public-office/live-state.json";
const ALLOWED = new Set(["manajer","peneliti","penulis","penjaga","sutradara","lisensi","pengisi_suara","editor","arsip","ceo","publisher","analis"]);
const STATES = new Set(["working","idle","waiting","error"]);
const safeState = state => STATES.has(state) ? state : null;
function authorized(req) {
  const expected = process.env.PUBLIC_ACTIVITY_INGEST_SECRET || "";
  const supplied = String(req.headers.authorization || "").replace(/^Bearer\\s+/i,"");
  if (!expected || !supplied) return false;
  const a=Buffer.from(expected), b=Buffer.from(supplied);
  return a.length===b.length && crypto.timingSafeEqual(a,b);
}
async function readState() {
  try {
    const item = await get(PATH,{access:"private"});
    if(item?.stream) return JSON.parse(await new Response(item.stream).text());
  } catch {}
  try { return JSON.parse(fs.readFileSync(path.join(process.cwd(),"private","status.json"),"utf8")); }
  catch { return {schema_version:3,updated_at:null,agents:{},videos:[],summary:{}}; }
}
export function mergeEvent(current, event) {
  const agents = { ...(current?.agents || {}) };
  const previousAt = Date.parse(agents[event.stage]?.updated_at || "");
  const incomingAt = Date.parse(event.at);
  if (Number.isFinite(previousAt) && previousAt >= incomingAt) return { accepted:true, stale:true, next:current };
  agents[event.stage] = { state:event.state, updated_at:event.at };
  const currentAt = Date.parse(current?.updated_at || "");
  return { accepted:true, stale:false, next:{
    schema_version:3,
    updated_at:Number.isFinite(currentAt) && currentAt > incomingAt ? new Date(currentAt).toISOString() : event.at,
    agents,
    videos:Array.isArray(current?.videos)?current.videos:[],
    summary:current?.summary && typeof current.summary==="object"?current.summary:{}
  }};
}
function validate(body) {
  if(!body || typeof body!=="object" || Array.isArray(body)) return null;
  if(!ALLOWED.has(body.stage) || !safeState(body.state)) return null;
  const at = typeof body.at==="string" ? Date.parse(body.at) : NaN;
  if(!Number.isFinite(at) || Math.abs(Date.now()-at)>5*60*1000) return null;
  return {stage:body.stage,state:body.state,at:new Date(at).toISOString()};
}
export default async function handler(req,res) {
  res.setHeader("Cache-Control","no-store, max-age=0");
  res.setHeader("X-Content-Type-Options","nosniff");
  res.setHeader("X-Frame-Options","DENY");
  res.setHeader("Referrer-Policy","no-referrer");
  if(req.method!=="POST"){res.statusCode=405;res.setHeader("Allow","POST");return res.end();}
  if(!authorized(req)){res.statusCode=401;return res.end(JSON.stringify({error:"UNAUTHORIZED"}));}
  let body;
  try {
    const raw=typeof req.body==="string"?req.body:JSON.stringify(req.body??{});
    if(Buffer.byteLength(raw)>4096) throw new Error("too large");
    body=JSON.parse(raw);
  } catch {res.statusCode=400;return res.end(JSON.stringify({error:"INVALID_JSON"}));}
  const event=validate(body);
  if(!event){res.statusCode=422;return res.end(JSON.stringify({error:"INVALID_ACTIVITY_EVENT"}));}
  try {
    const current=await readState();
    const merged=mergeEvent(current,event);
    if(!merged.stale) await put(PATH,JSON.stringify(merged.next),{
      access:"private",addRandomSuffix:false,allowOverwrite:true,contentType:"application/json",cacheControlMaxAge:1
    });
    res.statusCode=202;
    return res.end(JSON.stringify({accepted:true,stale:merged.stale,stage:event.stage,state:event.state,updated_at:event.at}));
  } catch {
    res.statusCode=503;
    return res.end(JSON.stringify({error:"ACTIVITY_STORE_UNAVAILABLE"}));
  }
}
