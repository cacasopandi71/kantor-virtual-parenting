"use strict";
const test=require("node:test");
const assert=require("node:assert/strict");
const crypto=require("node:crypto");
const auth=require("../api/_lib/auth.cjs");

process.env.AUTH_SESSION_SECRET="unit-test-only-secret-with-at-least-32-bytes";
process.env.CEO_GOOGLE_EMAIL="owner@example.com";
process.env.VERCEL_ENV="production";

function request(cookie) {
  return {headers:{cookie:cookie ? auth.SESSION_COOKIE+"="+encodeURIComponent(cookie) : ""}};
}

test("signed payload round-trips and rejects tampering",()=>{
  const token=auth.signed({role:"ceo",email:"owner@example.com"});
  assert.deepEqual(auth.verified(token),{role:"ceo",email:"owner@example.com"});
  assert.equal(auth.verified(token.slice(0,-1)+"x"),null);
});
test("CEO session accepts only allowlisted email",()=>{
  const token=auth.signed({role:"ceo",sub:"google-subject",email:"OWNER@example.com",exp:Math.floor(Date.now()/1000)+300});
  assert.equal(auth.session(request(token)).email,"OWNER@example.com");
  const other=auth.signed({role:"ceo",sub:"other",email:"other@example.com",exp:Math.floor(Date.now()/1000)+300});
  assert.equal(auth.session(request(other)),null);
});
test("expired and wrong-role sessions are rejected",()=>{
  const expired=auth.signed({role:"ceo",sub:"google-subject",email:"owner@example.com",exp:1});
  const wrongRole=auth.signed({role:"admin",sub:"google-subject",email:"owner@example.com",exp:Math.floor(Date.now()/1000)+300});
  assert.equal(auth.session(request(expired)),null);
  assert.equal(auth.session(request(wrongRole)),null);
});
test("malformed cookie cannot bypass authentication",()=>{
  assert.equal(auth.session({headers:{cookie:"kvp_ceo_session=%E0%A4%A"}}),null);
  assert.equal(auth.session({headers:{cookie:"kvp_ceo_session=forged"}}),null);
});

function response() {
  return {
    headers:{},statusCode:200,body:null,
    setHeader(k,v){this.headers[k]=v;},
    getHeader(k){return this.headers[k];},
    end(v){this.body=v;}
  };
}
test("CEO dashboard route redirects without a valid session",async()=>{
  const {default:ceoHandler}=await import("../api/ceo.mjs");
  const res=response();ceoHandler({method:"GET",headers:{}},res);
  assert.equal(res.statusCode,302);
  assert.equal(res.headers.Location,"/login?next=%2Fceo");
});
test("status endpoint rejects anonymous visitors",async()=>{
  const {default:statusHandler}=await import("../api/ceo-status.mjs");
  const res=response();statusHandler({method:"GET",headers:{}},res);
  assert.equal(res.statusCode,401);
  assert.equal(JSON.parse(res.body).error,"UNAUTHORIZED");
});
test("CEO session can read private status and dashboard",async()=>{
  const {default:ceoHandler}=await import("../api/ceo.mjs");
  const {default:statusHandler}=await import("../api/ceo-status.mjs");
  const token=auth.signed({role:"ceo",sub:"google-subject",email:"owner@example.com",exp:Math.floor(Date.now()/1000)+300});
  const req={method:"GET",headers:{cookie:auth.SESSION_COOKIE+"="+encodeURIComponent(token)}};
  const statusRes=response();statusHandler(req,statusRes);
  assert.equal(statusRes.statusCode,200);
  assert.equal(JSON.parse(statusRes.body).schema_version,2);
  const dashboardRes=response();ceoHandler(req,dashboardRes);
  assert.equal(dashboardRes.statusCode,200);
  assert.match(String(dashboardRes.body),/Kantor Virtual Albiruni Studio/);
  assert.match(String(dashboardRes.body),/Lanjutkan Pemrosesan YouTube/);
});


test("CEO approval endpoint is disabled in Preview before any operational work",async()=>{
  const {default:approveHandler}=await import("../api/ceo-approve.mjs");
  const prior=process.env.VERCEL_ENV;
  process.env.VERCEL_ENV="preview";
  const res=response();
  try {
    await approveHandler({
      method:"POST",
      headers:{origin:"https://dashboard.example",host:"dashboard.example","x-forwarded-proto":"https","sec-fetch-site":"same-origin"},
      body:{content_id:"paket-123"}
    },res);
  } finally { process.env.VERCEL_ENV=prior; }
  assert.equal(res.statusCode,403);
  assert.equal(JSON.parse(res.body).error,"APPROVAL_DISABLED_OUTSIDE_PRODUCTION");
});
test("CEO approval endpoint rejects anonymous and cross-site requests",async()=>{
  const {default:approveHandler}=await import("../api/ceo-approve.mjs");
  const anonymous=response();
  await approveHandler({method:"POST",headers:{origin:"https://dashboard.example",host:"dashboard.example"},body:{content_id:"paket-123"}},anonymous);
  assert.equal(anonymous.statusCode,401);
  const token=auth.signed({role:"ceo",sub:"google-subject",email:"owner@example.com",exp:Math.floor(Date.now()/1000)+300});
  const csrf=response();
  await approveHandler({
    method:"POST",
    headers:{cookie:auth.SESSION_COOKIE+"="+encodeURIComponent(token),origin:"https://attacker.example",host:"dashboard.example","sec-fetch-site":"cross-site"},
    body:{content_id:"paket-123"}
  },csrf);
  assert.equal(csrf.statusCode,403);
  assert.equal(JSON.parse(csrf.body).error,"CSRF_REJECTED");
});

test("CEO approval endpoint rejects an undersized Drive Bridge approval secret",async()=>{
  const {default:approveHandler}=await import("../api/ceo-approve.mjs");
  process.env.GITHUB_ACTIONS_TOKEN="unit-test-github-token";
  process.env.CEO_APPROVAL_SIGNING_SECRET="unit-test-approval-secret-at-least-32-bytes";
  process.env.DRIVE_BRIDGE_URL="https://script.google.com/macros/s/test/exec";
  process.env.DRIVE_BRIDGE_APPROVAL_SECRET="too-short";
  const token=auth.signed({role:"ceo",sub:"google-subject",email:"owner@example.com",exp:Math.floor(Date.now()/1000)+300});
  const res=response();
  await approveHandler({
    method:"POST",
    headers:{
      cookie:auth.SESSION_COOKIE+"="+encodeURIComponent(token),
      origin:"https://dashboard.example",
      host:"dashboard.example",
      "x-forwarded-proto":"https",
      "sec-fetch-site":"same-origin"
    },
    body:{content_id:"paket-123"}
  },res);
  assert.equal(res.statusCode,503);
  assert.equal(JSON.parse(res.body).error,"APPROVAL_NOT_CONFIGURED");
});

test("CEO approval endpoint records signed approval, moves the pair, and dispatches one content ID",async()=>{
  const {default:approveHandler}=await import("../api/ceo-approve.mjs");
  process.env.GITHUB_ACTIONS_TOKEN="unit-test-github-token";
  process.env.CEO_APPROVAL_SIGNING_SECRET="unit-test-approval-secret-at-least-32-bytes";
  process.env.DRIVE_BRIDGE_URL="https://script.google.com/macros/s/test/exec";
  process.env.DRIVE_BRIDGE_SECRET="unit-test-drive-secret";
  process.env.DRIVE_BRIDGE_APPROVAL_SECRET="unit-test-approval-bridge-secret-at-least-32-bytes";
  const manifest={
    id:"paket-123",title:"Video uji",stage:"ceo",status:"waiting",
    video:{file_id:"drive-video",sha256:"a".repeat(64),md5:"md5-video"},
    manifest_drive:{file_id:"drive-json"}
  };
  const calls=[];
  const originalFetch=global.fetch;
  global.fetch=async(url,options={})=>{
    calls.push({url:String(url),options});
    if(String(url).includes("/contents/state/manifests/paket-123.json?ref=main")) {
      return {ok:true,status:200,json:async()=>({
        sha:"manifest-blob-sha",
        content:Buffer.from(JSON.stringify(manifest)).toString("base64")
      })};
    }
    if(String(url).includes("/contents/state/manifests/paket-123.json")) {
      const saved=JSON.parse(Buffer.from(JSON.parse(options.body).content,"base64").toString("utf8"));
      return {ok:true,status:200,json:async()=>({content:{sha:"new-sha"},saved})};
    }
    if(String(url)==="https://script.google.com/macros/s/test/exec") {
      const envelope=JSON.parse(options.body);
      const expected=crypto.createHmac("sha256",process.env.DRIVE_BRIDGE_APPROVAL_SECRET)
        .update(envelope.timestamp+"\n"+envelope.nonce+"\n"+envelope.payload).digest("hex");
      assert.equal(envelope.signature,expected);
      const p=JSON.parse(envelope.payload);
      assert.equal(p.action,"approve_and_move_pair");
      assert.equal(p.video_file_id,"drive-video");
      assert.equal(p.manifest_file_id,"drive-json");
      return {ok:true,status:200,json:async()=>({ok:true,result:{
        content_id:"paket-123",video_file_id:"drive-video",manifest_file_id:"drive-json",
        destination:"approved",video_moved:true,manifest_moved:true,already_moved:false
      }})};
    }
    if(String(url).endsWith("/actions/workflows/publisher-youtube.yml/dispatches")) {
      assert.deepEqual(JSON.parse(options.body),{ref:"main",inputs:{content_id:"paket-123"}});
      return {ok:true,status:204,json:async()=>null};
    }
    throw new Error("Unexpected fetch URL: "+url);
  };
  const token=auth.signed({role:"ceo",sub:"google-subject",email:"owner@example.com",exp:Math.floor(Date.now()/1000)+300});
  const res=response();
  try {
    await approveHandler({
      method:"POST",
      headers:{
        cookie:auth.SESSION_COOKIE+"="+encodeURIComponent(token),
        origin:"https://dashboard.example",
        host:"dashboard.example",
        "x-forwarded-proto":"https",
        "sec-fetch-site":"same-origin"
      },
      body:{content_id:"paket-123"}
    },res);
  } finally { global.fetch=originalFetch; }
  assert.equal(res.statusCode,202);
  assert.equal(JSON.parse(res.body).publisher,"dispatched");
  assert.equal(calls.length,4);
  const put=JSON.parse(calls[1].options.body);
  const approved=JSON.parse(Buffer.from(put.content,"base64").toString("utf8"));
  assert.equal(approved.status,"approved");
  assert.equal(approved.stage,"publisher");
  assert.equal(approved.approval.method,"dashboard");
  assert.equal(approved.approval.decided_by,"owner@example.com");
  const event={
    content_id:approved.id,decision:approved.approval.decision,
    decided_at:approved.approval.decided_at,decided_by:approved.approval.decided_by,
    file_id:approved.approval.file_id,manifest_file_id:approved.approval.manifest_file_id,
    method:approved.approval.method,sha256:approved.approval.sha256
  };
  const canonical=JSON.stringify(Object.fromEntries(Object.entries(event).sort(([a],[b])=>a<b?-1:a>b?1:0)));
  const signature=crypto.createHmac("sha256",process.env.CEO_APPROVAL_SIGNING_SECRET).update(canonical).digest("hex");
  assert.equal(approved.approval.signature,signature);
});

function jwtFor(privateKey,claims) {
  const header=Buffer.from(JSON.stringify({alg:"RS256",typ:"JWT",kid:"unit-test-kid"})).toString("base64url");
  const payload=Buffer.from(JSON.stringify(claims)).toString("base64url");
  const data=header+"."+payload;
  return data+"."+crypto.sign("RSA-SHA256",Buffer.from(data),privateKey).toString("base64url");
}
async function runGoogleCallback(email) {
  const {default:callbackHandler}=await import("../api/auth/callback.mjs");
  process.env.GOOGLE_CLIENT_ID="unit-test-google-client";
  process.env.GOOGLE_CLIENT_SECRET="unit-test-google-secret";
  process.env.APP_BASE_URL="https://kantor-virtual-parenting.vercel.app";
  const pair=crypto.generateKeyPairSync("rsa",{modulusLength:2048});
  const now=Math.floor(Date.now()/1000),nonce="nonce-for-test",state="state-for-test";
  const idToken=jwtFor(pair.privateKey,{
    iss:"https://accounts.google.com",aud:process.env.GOOGLE_CLIENT_ID,
    exp:now+300,iat:now,nonce,sub:"google-test-subject",
    email,email_verified:true
  });
  const jwk=pair.publicKey.export({format:"jwk"});
  Object.assign(jwk,{kid:"unit-test-kid",use:"sig",alg:"RS256"});
  const originalFetch=global.fetch;
  global.fetch=async url=>{
    if(String(url).includes("/token"))return {ok:true,json:async()=>({id_token:idToken})};
    if(String(url).includes("/certs"))return {ok:true,json:async()=>({keys:[jwk]})};
    throw new Error("Unexpected test URL");
  };
  const flow=auth.signed({state,nonce,verifier:"unit-test-verifier",exp:now+300});
  const res=response();
  try {
    await callbackHandler({
      method:"GET",
      url:"/api/auth/callback?code=unit-test-code&state="+state,
      headers:{cookie:auth.FLOW_COOKIE+"="+encodeURIComponent(flow)}
    },res);
  } finally { global.fetch=originalFetch; }
  return res;
}
test("Google callback issues CEO session only for the allowlisted identity",async()=>{
  const res=await runGoogleCallback("owner@example.com");
  assert.equal(res.statusCode,302);
  assert.equal(res.headers.Location,"/ceo");
  const set= [].concat(res.headers["Set-Cookie"]||[]);
  const sessionCookie=set.find(x=>x.startsWith(auth.SESSION_COOKIE+"="));
  assert.ok(sessionCookie);
  const token=decodeURIComponent(sessionCookie.split(";")[0].split("=").slice(1).join("="));
  assert.equal(auth.session(request(token)).email,"owner@example.com");
});
test("Google callback denies a different Google account",async()=>{
  const res=await runGoogleCallback("intruder@example.com");
  assert.equal(res.statusCode,302);
  assert.equal(res.headers.Location,"/login?error=access_denied");
  const set=[].concat(res.headers["Set-Cookie"]||[]);
  assert.equal(set.some(x=>x.startsWith(auth.SESSION_COOKIE+"=")),false);
});


test("CEO approval retries Publisher dispatch after Drive pair was already moved",async()=>{
  const {default:approveHandler}=await import("../api/ceo-approve.mjs");
  process.env.GITHUB_ACTIONS_TOKEN="unit-test-github-token";
  process.env.CEO_APPROVAL_SIGNING_SECRET="unit-test-approval-secret-at-least-32-bytes";
  process.env.DRIVE_BRIDGE_URL="https://script.google.com/macros/s/test/exec";
  process.env.DRIVE_BRIDGE_APPROVAL_SECRET="unit-test-approval-bridge-secret-at-least-32-bytes";
  const bridgeSecret=process.env.DRIVE_BRIDGE_APPROVAL_SECRET;
  const manifest={
    id:"paket-retry",title:"Video uji",stage:"ceo",status:"waiting",
    video:{file_id:"drive-video",sha256:"b".repeat(64),md5:"md5-video"},
    manifest_drive:{file_id:"drive-json"}
  };
  let current=manifest, saves=0, bridgeCalls=0, dispatchCalls=0;
  const originalFetch=global.fetch;
  global.fetch=async(url,options={})=>{
    const target=String(url);
    if(target.includes("/contents/state/manifests/paket-retry.json?ref=main")) {
      return {ok:true,status:200,json:async()=>({
        sha:"sha-"+saves,
        content:Buffer.from(JSON.stringify(current)).toString("base64")
      })};
    }
    if(target.includes("/contents/state/manifests/paket-retry.json")) {
      current=JSON.parse(Buffer.from(JSON.parse(options.body).content,"base64").toString("utf8"));
      saves++;
      return {ok:true,status:200,json:async()=>({content:{sha:"saved-"+saves}})};
    }
    if(target==="https://script.google.com/macros/s/test/exec") {
      const envelope=JSON.parse(options.body);
      const expected=crypto.createHmac("sha256",bridgeSecret)
        .update(envelope.timestamp+"\n"+envelope.nonce+"\n"+envelope.payload).digest("hex");
      assert.equal(envelope.signature,expected);
      bridgeCalls++;
      return {ok:true,status:200,json:async()=>({ok:true,result:{
        content_id:"paket-retry",video_file_id:"drive-video",manifest_file_id:"drive-json",
        destination:"approved",video_moved:true,manifest_moved:true,already_moved:true
      }})};
    }
    if(target.endsWith("/actions/workflows/publisher-youtube.yml/dispatches")) {
      dispatchCalls++;
      return dispatchCalls===1
        ? {ok:false,status:502,json:async()=>({})}
        : {ok:true,status:204,json:async()=>null};
    }
    throw new Error("Unexpected fetch URL: "+target);
  };
  const token=auth.signed({role:"ceo",sub:"google-subject",email:"owner@example.com",exp:Math.floor(Date.now()/1000)+300});
  const makeRequest=()=>({
    method:"POST",
    headers:{
      cookie:auth.SESSION_COOKIE+"="+encodeURIComponent(token),
      origin:"https://dashboard.example",host:"dashboard.example",
      "x-forwarded-proto":"https","sec-fetch-site":"same-origin"
    },
    body:{content_id:"paket-retry"}
  });
  const first=response(), second=response();
  try {
    await approveHandler(makeRequest(),first);
    await approveHandler(makeRequest(),second);
  } finally { global.fetch=originalFetch; }
  assert.equal(first.statusCode,503);
  assert.equal(JSON.parse(first.body).error,"PUBLISHER_DISPATCH_UNAVAILABLE");
  assert.equal(second.statusCode,202);
  assert.equal(JSON.parse(second.body).drive_move,"already_moved");
  assert.equal(JSON.parse(second.body).publisher,"dispatched");
  assert.equal(current.status,"approved");
  assert.equal(current.stage,"publisher");
  assert.equal(saves,1);
  assert.equal(bridgeCalls,2);
  assert.equal(dispatchCalls,2);
});


test("CEO approval reloads the signed winner after manifest PUT conflict",async()=>{
  const {default:approveHandler}=await import("../api/ceo-approve.mjs");
  const secret="unit-test-approval-secret-at-least-32-bytes";
  const bridgeSecret="unit-test-approval-bridge-secret-at-least-32-bytes";
  Object.assign(process.env,{
    GITHUB_ACTIONS_TOKEN:"unit-test-github-token",
    CEO_APPROVAL_SIGNING_SECRET:secret,
    DRIVE_BRIDGE_URL:"https://script.google.com/macros/s/test/exec",
    DRIVE_BRIDGE_APPROVAL_SECRET:bridgeSecret
  });
  const id="paket-conflict";
  const waiting={
    id,stage:"ceo",status:"waiting",
    video:{file_id:"drive-video",sha256:"c".repeat(64)},
    manifest_drive:{file_id:"drive-json"}
  };
  const event={
    content_id:id,decision:"approved",decided_at:"2026-12-05T00:00:00.000Z",
    decided_by:"owner@example.com",file_id:"drive-video",manifest_file_id:"drive-json",
    method:"dashboard",sha256:"c".repeat(64)
  };
  const canonical=value=>{
    if(Array.isArray(value))return "["+value.map(canonical).join(",")+"]";
    if(value&&typeof value==="object")return "{"+Object.keys(value).sort().map(k=>JSON.stringify(k)+":"+canonical(value[k])).join(",")+"}";
    return JSON.stringify(value);
  };
  const approved={
    ...waiting,stage:"publisher",status:"approved",
    approval:{...event,signature:crypto.createHmac("sha256",secret).update(canonical(event)).digest("hex")}
  };
  let reads=0, bridgeCalls=0, dispatchCalls=0;
  const originalFetch=global.fetch;
  global.fetch=async(url,options={})=>{
    const target=String(url);
    if(target.includes("/contents/state/manifests/paket-conflict.json?ref=main")) {
      reads++;
      const selected=reads===1?waiting:approved;
      return {ok:true,status:200,json:async()=>({
        sha:reads===1?"stale-sha":"winning-sha",
        content:Buffer.from(JSON.stringify(selected)).toString("base64")
      })};
    }
    if(target.includes("/contents/state/manifests/paket-conflict.json")) {
      return {ok:false,status:409,json:async()=>({})};
    }
    if(target==="https://script.google.com/macros/s/test/exec") {
      const envelope=JSON.parse(options.body);
      const expected=crypto.createHmac("sha256",bridgeSecret)
        .update(envelope.timestamp+"\n"+envelope.nonce+"\n"+envelope.payload).digest("hex");
      assert.equal(envelope.signature,expected);
      bridgeCalls++;
      return {ok:true,status:200,json:async()=>({ok:true,result:{
        content_id:id,video_file_id:"drive-video",manifest_file_id:"drive-json",
        destination:"approved",video_moved:true,manifest_moved:true,already_moved:true
      }})};
    }
    if(target.endsWith("/actions/workflows/publisher-youtube.yml/dispatches")) {
      dispatchCalls++;
      return {ok:true,status:204,json:async()=>null};
    }
    throw new Error("Unexpected fetch URL: "+target);
  };
  const token=auth.signed({role:"ceo",sub:"google-subject",email:"owner@example.com",exp:Math.floor(Date.now()/1000)+300});
  const res=response();
  try {
    await approveHandler({
      method:"POST",
      headers:{
        cookie:auth.SESSION_COOKIE+"="+encodeURIComponent(token),
        origin:"https://dashboard.example",host:"dashboard.example",
        "x-forwarded-proto":"https","sec-fetch-site":"same-origin"
      },
      body:{content_id:id}
    },res);
  } finally { global.fetch=originalFetch; }
  assert.equal(res.statusCode,202);
  assert.equal(reads,2);
  assert.equal(bridgeCalls,1);
  assert.equal(dispatchCalls,1);
});


test("concurrent CEO approvals converge on the signed manifest winner",async()=>{
  const {default:approveHandler}=await import("../api/ceo-approve.mjs");
  const secret="unit-test-approval-secret-at-least-32-bytes";
  const bridgeSecret="unit-test-approval-bridge-secret-at-least-32-bytes";
  Object.assign(process.env,{
    GITHUB_ACTIONS_TOKEN:"unit-test-github-token",
    CEO_APPROVAL_SIGNING_SECRET:secret,
    DRIVE_BRIDGE_URL:"https://script.google.com/macros/s/test/exec",
    DRIVE_BRIDGE_APPROVAL_SECRET:bridgeSecret
  });
  const id="paket-race";
  const waiting={
    id,stage:"ceo",status:"waiting",
    video:{file_id:"drive-video",sha256:"d".repeat(64)},
    manifest_drive:{file_id:"drive-json"}
  };
  const canonical=value=>{
    if(Array.isArray(value))return "["+value.map(canonical).join(",")+"]";
    if(value&&typeof value==="object")return "{"+Object.keys(value).sort().map(k=>JSON.stringify(k)+":"+canonical(value[k])).join(",")+"}";
    return JSON.stringify(value);
  };
  let reads=0, puts=0, bridgeCalls=0, dispatchCalls=0, winner=null;
  let releaseReads;
  const bothRead=new Promise(resolve=>{releaseReads=resolve;});
  const originalFetch=global.fetch;
  global.fetch=async(url,options={})=>{
    const target=String(url);
    if(target.includes("/contents/state/manifests/paket-race.json?ref=main")) {
      reads++;
      if(reads<=2) {
        if(reads===2)releaseReads();
        await bothRead;
        return {ok:true,status:200,json:async()=>({
          sha:"same-stale-sha",
          content:Buffer.from(JSON.stringify(waiting)).toString("base64")
        })};
      }
      return {ok:true,status:200,json:async()=>({
        sha:"winner-sha",
        content:Buffer.from(JSON.stringify(winner)).toString("base64")
      })};
    }
    if(target.includes("/contents/state/manifests/paket-race.json")) {
      puts++;
      if(puts===1) {
        winner=JSON.parse(Buffer.from(JSON.parse(options.body).content,"base64").toString("utf8"));
        return {ok:true,status:200,json:async()=>({content:{sha:"winner-sha"}})};
      }
      return {ok:false,status:409,json:async()=>({})};
    }
    if(target==="https://script.google.com/macros/s/test/exec") {
      const envelope=JSON.parse(options.body);
      const expected=crypto.createHmac("sha256",bridgeSecret)
        .update(envelope.timestamp+"\n"+envelope.nonce+"\n"+envelope.payload).digest("hex");
      assert.equal(envelope.signature,expected);
      bridgeCalls++;
      return {ok:true,status:200,json:async()=>({ok:true,result:{
        content_id:id,video_file_id:"drive-video",manifest_file_id:"drive-json",
        destination:"approved",video_moved:true,manifest_moved:true,already_moved:bridgeCalls>1
      }})};
    }
    if(target.endsWith("/actions/workflows/publisher-youtube.yml/dispatches")) {
      dispatchCalls++;
      return {ok:true,status:204,json:async()=>null};
    }
    throw new Error("Unexpected fetch URL: "+target);
  };
  const token=auth.signed({role:"ceo",sub:"google-subject",email:"owner@example.com",exp:Math.floor(Date.now()/1000)+300});
  const makeRequest=()=>({
    method:"POST",
    headers:{
      cookie:auth.SESSION_COOKIE+"="+encodeURIComponent(token),
      origin:"https://dashboard.example",host:"dashboard.example",
      "x-forwarded-proto":"https","sec-fetch-site":"same-origin"
    },
    body:{content_id:id}
  });
  const first=response(), second=response();
  try {
    await Promise.all([
      approveHandler(makeRequest(),first),
      approveHandler(makeRequest(),second)
    ]);
  } finally { global.fetch=originalFetch; }
  assert.equal(first.statusCode,202);
  assert.equal(second.statusCode,202);
  assert.equal(reads,3);
  assert.equal(puts,2);
  assert.equal(bridgeCalls,2);
  assert.equal(dispatchCalls,2);
  assert.equal(winner.status,"approved");
  assert.equal(winner.stage,"publisher");
  assert.equal(winner.approval.decided_by,"owner@example.com");
  const event={
    content_id:winner.id,decision:winner.approval.decision,
    decided_at:winner.approval.decided_at,decided_by:winner.approval.decided_by,
    file_id:winner.approval.file_id,manifest_file_id:winner.approval.manifest_file_id,
    method:winner.approval.method,sha256:winner.approval.sha256
  };
  assert.equal(winner.approval.signature,crypto.createHmac("sha256",secret).update(canonical(event)).digest("hex"));
});


test("CEO approval conflict reload rejects invalid signature and a different CEO",async()=>{
  const {default:approveHandler}=await import("../api/ceo-approve.mjs");
  const secret="unit-test-approval-secret-at-least-32-bytes";
  const bridgeSecret="unit-test-approval-bridge-secret-at-least-32-bytes";
  Object.assign(process.env,{
    GITHUB_ACTIONS_TOKEN:"unit-test-github-token",
    CEO_APPROVAL_SIGNING_SECRET:secret,
    DRIVE_BRIDGE_URL:"https://script.google.com/macros/s/test/exec",
    DRIVE_BRIDGE_APPROVAL_SECRET:bridgeSecret
  });
  const canonical=value=>{
    if(Array.isArray(value))return "["+value.map(canonical).join(",")+"]";
    if(value&&typeof value==="object")return "{"+Object.keys(value).sort().map(k=>JSON.stringify(k)+":"+canonical(value[k])).join(",")+"}";
    return JSON.stringify(value);
  };
  const token=auth.signed({role:"ceo",sub:"google-subject",email:"owner@example.com",exp:Math.floor(Date.now()/1000)+300});
  for(const scenario of ["invalid_signature","different_ceo"]) {
    const id="paket-"+scenario;
    const waiting={
      id,stage:"ceo",status:"waiting",
      video:{file_id:"drive-video",sha256:"e".repeat(64)},
      manifest_drive:{file_id:"drive-json"}
    };
    const event={
      content_id:id,decision:"approved",decided_at:"2026-12-05T00:00:00.000Z",
      decided_by:scenario==="different_ceo"?"other@example.com":"owner@example.com",
      file_id:"drive-video",manifest_file_id:"drive-json",method:"dashboard",sha256:"e".repeat(64)
    };
    const signature=crypto.createHmac("sha256",secret).update(canonical(event)).digest("hex");
    const approved={
      ...waiting,stage:"publisher",status:"approved",
      approval:{...event,signature:scenario==="invalid_signature"?"0".repeat(64):signature}
    };
    let reads=0,bridgeCalls=0,dispatchCalls=0;
    const originalFetch=global.fetch;
    global.fetch=async(url,options={})=>{
      const target=String(url);
      if(target.includes("/contents/state/manifests/"+id+".json?ref=main")) {
        reads++;
        const selected=reads===1?waiting:approved;
        return {ok:true,status:200,json:async()=>({
          sha:reads===1?"stale-sha":"winning-sha",
          content:Buffer.from(JSON.stringify(selected)).toString("base64")
        })};
      }
      if(target.includes("/contents/state/manifests/"+id+".json")) {
        return {ok:false,status:409,json:async()=>({})};
      }
      if(target==="https://script.google.com/macros/s/test/exec") {bridgeCalls++;return {ok:true,status:200,json:async()=>({ok:true,result:{}})};}
      if(target.endsWith("/actions/workflows/publisher-youtube.yml/dispatches")) {dispatchCalls++;return {ok:true,status:204,json:async()=>null};}
      throw new Error("Unexpected fetch URL: "+target);
    };
    const res=response();
    try {
      await approveHandler({
        method:"POST",
        headers:{
          cookie:auth.SESSION_COOKIE+"="+encodeURIComponent(token),
          origin:"https://dashboard.example",host:"dashboard.example",
          "x-forwarded-proto":"https","sec-fetch-site":"same-origin"
        },
        body:{content_id:id}
      },res);
    } finally {global.fetch=originalFetch;}
    assert.equal(res.statusCode,409,scenario);
    assert.equal(JSON.parse(res.body).error,"APPROVAL_STATE_CONFLICT",scenario);
    assert.equal(reads,2,scenario);
    assert.equal(bridgeCalls,0,scenario);
    assert.equal(dispatchCalls,0,scenario);
  }
});
