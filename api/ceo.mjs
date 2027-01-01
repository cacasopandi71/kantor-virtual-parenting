import fs from "node:fs";
import path from "node:path";
import auth from "./_lib/auth.cjs";
const { session, redirect, securityHeaders }=auth;
export default function handler(req,res){
  securityHeaders(res);
  if(req.method!=="GET"){res.statusCode=405;res.setHeader("Allow","GET");return res.end("Method Not Allowed");}
  let current; try { current=session(req); } catch { res.statusCode=503; return res.end("Autentikasi CEO belum dikonfigurasi."); }
  if(!current) return redirect(res,"/login?next=%2Fceo");
  try {
    const source=fs.readFileSync(path.join(process.cwd(),"private","ceo-dashboard.html"),"utf8");
    const approvalEnabled=process.env.VERCEL_ENV==="production";
    const html=source.replaceAll("__CEO_APPROVAL_ENABLED__",JSON.stringify(approvalEnabled));
    res.statusCode=200;res.setHeader("Content-Type","text/html; charset=utf-8");res.setHeader("Content-Length",Buffer.byteLength(html));res.end(html);
  } catch {
    res.statusCode=503;res.end("Dashboard CEO belum tersedia.");
  }
}
