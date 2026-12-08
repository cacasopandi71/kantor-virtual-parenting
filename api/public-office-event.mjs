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
  const supplied = String(req.headers.authorization || "").replace(/^Bearer\s+/i,"");
  if (!expected || !supplied) return false;
  const a=Buffer.from(expected), b=Buffer.from(supplied);
  return a.length===b.length && crypto.timingSafeEqual(a,b);
}

function fallbackState() {
  try { return JSON.parse(fs.readFileSync(path.join(process.cwd(),"private","status.json"),"utf8")); }
  catch { return {schema_version:3,updated_at:null,agents:{},videos:[],summary:{}}; }
}

/**
 * Read the live snapshot. Vercel Blob get() returns null when the pathname
 * does not exist; only that missing-object case may use the bundled seed.
 */
export async function readBlobState(getBlob = get, loadFallback = fallbackState) {
  try {
    const item = await getBlob(PATH,{access:"private"});
    if (item === null) return { snapshot:loadFallback(), etag:null };
    if (item?.stream) {
      const snapshot = JSON.parse(await new Response(item.stream).text());
      // The SDK exposes the ETag under item.blob.etag.
      return { snapshot, etag:item.blob?.etag || item.etag || null };
    }
    throw new Error("Blob state returned no stream");
  } catch (error) {
    // Only a genuinely missing blob may fall back to the bundled initial snapshot.
    if (error?.status === 404 || error?.statusCode === 404 || error?.code === "blob_not_found" || error?.name === "BlobNotFoundError") {
      return { snapshot:loadFallback(), etag:null };
    }
    throw error;
  }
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

function isWriteConflict(error) {
  return error?.status === 409 || error?.status === 412 ||
    error?.name === "BlobPreconditionFailedError" ||
    error?.code === "blob_precondition_failed" ||
    error?.code === "blob_already_exists";
}

/**
 * Apply an event with optimistic concurrency control.
 * The adapter contract keeps the retry loop independently testable.
 */
export async function applyEvent(event, storage, maxAttempts = 5, wait = ms => new Promise(resolve => setTimeout(resolve, ms))) {
  for (let attempt=0; attempt<maxAttempts; attempt++) {
    try {
      const {snapshot,etag} = await storage.read();
      const merged = mergeEvent(snapshot,event);
      if (merged.stale) return {accepted:true,stale:true,next:snapshot,attempts:attempt+1};
      await storage.write(merged.next,etag);
      return {accepted:true,stale:false,next:merged.next,attempts:attempt+1};
    } catch (error) {
      const status = error?.status ?? error?.statusCode ?? error?.response?.status;
      const transient = isWriteConflict(error) || status === 408 || status === 425 ||
        status === 429 || (Number.isInteger(status) && status >= 500);
      if (!transient || attempt === maxAttempts-1) throw error;
      await wait(Math.min(100 * (2 ** attempt), 1000));
    }
  }
  throw new Error("ACTIVITY_WRITE_RETRIES_EXHAUSTED");
}

const blobStorage = {
  read: readBlobState,
  write: (snapshot,etag) => put(PATH,JSON.stringify(snapshot),{
    access:"private",
    addRandomSuffix:false,
    allowOverwrite:Boolean(etag),
    ...(etag ? {ifMatch:etag} : {}),
    contentType:"application/json",
    cacheControlMaxAge:60
  })
};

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
    const result=await applyEvent(event,blobStorage);
    res.statusCode=202;
    return res.end(JSON.stringify({accepted:true,stale:result.stale,stage:event.stage,state:event.state,updated_at:event.at,retries:result.attempts-1}));
  } catch {
    res.statusCode=503;
    return res.end(JSON.stringify({error:"ACTIVITY_STORE_UNAVAILABLE"}));
  }
}
