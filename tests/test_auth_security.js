"use strict";
const test=require("node:test");
const assert=require("node:assert/strict");
const crypto=require("node:crypto");
const auth=require("../api/_lib/auth.cjs");

process.env.AUTH_SESSION_SECRET="unit-test-only-secret-with-at-least-32-bytes";
process.env.CEO_GOOGLE_EMAIL="owner@example.com";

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
