import crypto from "node:crypto";
import auth from "../_lib/auth.cjs";
const { FLOW_COOKIE, SESSION_COOKIE, SESSION_SECONDS, cookies, verified, signed, setCookie, clearCookie, requireConfig, redirect, securityHeaders } = auth;

async function verifyGoogleIdToken(token, expectedNonce) {
  const parts=String(token||"").split(".");
  if(parts.length!==3) throw new Error("Invalid identity token");
  const header=JSON.parse(Buffer.from(parts[0],"base64url").toString("utf8"));
  const claims=JSON.parse(Buffer.from(parts[1],"base64url").toString("utf8"));
  if(header.alg!=="RS256" || !header.kid) throw new Error("Invalid token algorithm");
  const response=await fetch("https://www.googleapis.com/oauth2/v3/certs",{headers:{accept:"application/json"},signal:AbortSignal.timeout(8000)});
  if(!response.ok) throw new Error("Google signing keys unavailable");
  const jwks=await response.json();
  const jwk=(jwks.keys||[]).find(k=>k.kid===header.kid && k.kty==="RSA" && k.use==="sig");
  if(!jwk) throw new Error("Unknown Google signing key");
  const key=crypto.createPublicKey({key:jwk,format:"jwk"});
  const valid=crypto.verify("RSA-SHA256",Buffer.from(parts[0]+"."+parts[1]),key,Buffer.from(parts[2],"base64url"));
  if(!valid) throw new Error("Invalid Google token signature");
  const now=Math.floor(Date.now()/1000);
  const issuer=["accounts.google.com","https://accounts.google.com"];
  if(!issuer.includes(claims.iss) || claims.aud!==process.env.GOOGLE_CLIENT_ID ||
     !Number.isFinite(claims.exp) || claims.exp<=now || !Number.isFinite(claims.iat) ||
     claims.iat>now+60 || claims.iat<now-600 || claims.nonce!==expectedNonce ||
     !claims.sub || !claims.email || !(claims.email_verified===true || claims.email_verified==="true")) {
    throw new Error("Google identity claims rejected");
  }
  const expected=(process.env.CEO_GOOGLE_EMAIL||"").trim().toLowerCase();
  if(String(claims.email).toLowerCase()!==expected) throw new Error("CEO account not allowed");
  return {sub:String(claims.sub),email:String(claims.email).toLowerCase()};
}

export default async function handler(req,res) {
  securityHeaders(res);
  if (process.env.VERCEL_ENV === "preview" && process.env.NEON_AUTH_BASE_URL) { res.statusCode = 404; return res.end("Not Found"); }
  if(req.method!=="GET"){res.statusCode=405;res.setHeader("Allow","GET");return res.end("Method Not Allowed");}
  try {
    requireConfig();
    const query=new URL(req.url,"https://local.invalid").searchParams;
    const flow=verified(cookies(req)[FLOW_COOKIE]);
    const state=query.get("state"),code=query.get("code");
    if(!flow || !Number.isFinite(flow.exp) || flow.exp<=Math.floor(Date.now()/1000) ||
       !state || !code || state!==flow.state || query.has("error")) throw new Error("OAuth state rejected");
    const form=new URLSearchParams({
      code,client_id:process.env.GOOGLE_CLIENT_ID,client_secret:process.env.GOOGLE_CLIENT_SECRET,
      redirect_uri:process.env.APP_BASE_URL+"/api/auth/callback",grant_type:"authorization_code",code_verifier:flow.verifier
    });
    const response=await fetch("https://oauth2.googleapis.com/token",{method:"POST",headers:{"content-type":"application/x-www-form-urlencoded"},body:form,signal:AbortSignal.timeout(10000)});
    const tokens=await response.json();
    if(!response.ok || !tokens.id_token) throw new Error("Google token exchange failed");
    const identity=await verifyGoogleIdToken(tokens.id_token,flow.nonce);
    const now=Math.floor(Date.now()/1000);
    setCookie(res,SESSION_COOKIE,signed({role:"ceo",sub:identity.sub,email:identity.email,iat:now,exp:now+SESSION_SECONDS}),SESSION_SECONDS);
    clearCookie(res,FLOW_COOKIE);
    return redirect(res,"/ceo");
  } catch {
    clearCookie(res,FLOW_COOKIE);
    return redirect(res,"/login?error=access_denied");
  }
}
