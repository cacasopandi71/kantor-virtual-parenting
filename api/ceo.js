"use strict";
const fs=require("node:fs");
const path=require("node:path");
const { session, redirect, securityHeaders }=require("./_lib/auth");
module.exports=function handler(req,res){
  securityHeaders(res);
  if(req.method!=="GET"){res.statusCode=405;res.setHeader("Allow","GET");return res.end("Method Not Allowed");}
  let current; try { current=session(req); } catch { res.statusCode=503; return res.end("Autentikasi CEO belum dikonfigurasi."); }\n  if(!current) return redirect(res,"/login?next=%2Fceo");
  try {
    const html=fs.readFileSync(path.join(process.cwd(),"private","ceo-dashboard.html"));
    res.statusCode=200;res.setHeader("Content-Type","text/html; charset=utf-8");res.setHeader("Content-Length",html.length);res.end(html);
  } catch {
    res.statusCode=503;res.end("Dashboard CEO belum tersedia.");
  }
};
