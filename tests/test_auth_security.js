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
