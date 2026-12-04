import crypto from "node:crypto";
import auth from "../_lib/auth.cjs";
const { FLOW_COOKIE, FLOW_SECONDS, signed, setCookie, requireConfig, redirect, securityHeaders } = auth;

export default async function handler(req, res) {
  securityHeaders(res);
  if (process.env.VERCEL_ENV === "preview" && process.env.NEON_AUTH_BASE_URL) { res.statusCode = 404; return res.end("Not Found"); }
  if (req.method !== "GET") { res.statusCode=405; res.setHeader("Allow","GET"); return res.end("Method Not Allowed"); }
  try {
    requireConfig();
    const state=crypto.randomBytes(32).toString("base64url");
    const nonce=crypto.randomBytes(32).toString("base64url");
    const verifier=crypto.randomBytes(48).toString("base64url");
    const challenge=crypto.createHash("sha256").update(verifier).digest("base64url");
    const now=Math.floor(Date.now()/1000);
    setCookie(res,FLOW_COOKIE,signed({state,nonce,verifier,exp:now+FLOW_SECONDS}),FLOW_SECONDS);
    const url=new URL("https://accounts.google.com/o/oauth2/v2/auth");
    url.searchParams.set("client_id",process.env.GOOGLE_CLIENT_ID);
    url.searchParams.set("redirect_uri",process.env.APP_BASE_URL+"/api/auth/callback");
    url.searchParams.set("response_type","code");
    url.searchParams.set("scope","openid email profile");
    url.searchParams.set("state",state);
    url.searchParams.set("nonce",nonce);
    url.searchParams.set("code_challenge",challenge);
    url.searchParams.set("code_challenge_method","S256");
    url.searchParams.set("prompt","select_account");
    return redirect(res,url.toString());
  } catch {
    res.statusCode=503; res.end("Login CEO belum dikonfigurasi. Hubungi administrator.");
  }
}
