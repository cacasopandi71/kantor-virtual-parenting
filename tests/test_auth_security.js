"use strict";
const test=require("node:test");
const assert=require("node:assert/strict");
const auth=require("../api/_lib/auth");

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

const ceoHandler=require("../api/ceo");
const statusHandler=require("../api/ceo-status");
function response() {
  return {
    headers:{},statusCode:200,body:null,
    setHeader(k,v){this.headers[k]=v;},
    getHeader(k){return this.headers[k];},
    end(v){this.body=v;}
  };
}
test("CEO dashboard route redirects without a valid session",()=>{
  const res=response();ceoHandler({method:"GET",headers:{}},res);
  assert.equal(res.statusCode,302);
  assert.equal(res.headers.Location,"/login?next=%2Fceo");
});
test("status endpoint rejects anonymous visitors",()=>{
  const res=response();statusHandler({method:"GET",headers:{}},res);
  assert.equal(res.statusCode,401);
  assert.equal(JSON.parse(res.body).error,"UNAUTHORIZED");
});
test("CEO session can read private status and dashboard",()=>{
  const token=auth.signed({role:"ceo",sub:"google-subject",email:"owner@example.com",exp:Math.floor(Date.now()/1000)+300});
  const req={method:"GET",headers:{cookie:auth.SESSION_COOKIE+"="+encodeURIComponent(token)}};
  const statusRes=response();statusHandler(req,statusRes);
  assert.equal(statusRes.statusCode,200);
  assert.equal(JSON.parse(statusRes.body).schema_version,2);
  const dashboardRes=response();ceoHandler(req,dashboardRes);
  assert.equal(dashboardRes.statusCode,200);
  assert.match(String(dashboardRes.body),/Kantor Virtual Parenting ID/);
});
