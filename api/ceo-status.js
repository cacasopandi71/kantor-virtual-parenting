"use strict";
const fs=require("node:fs");
const path=require("node:path");
const { session, securityHeaders }=require("./_lib/auth");
module.exports=function handler(req,res){
  securityHeaders(res);
  if(req.method!=="GET"){res.statusCode=405;res.setHeader("Allow","GET");return res.end("Method Not Allowed");}
  let current; try { current=session(req); } catch { res.statusCode=503;res.setHeader("Content-Type","application/json; charset=utf-8");return res.end(JSON.stringify({error:"AUTH_NOT_CONFIGURED"})); }\n  if(!current){res.statusCode=401;res.setHeader("Content-Type","application/json; charset=utf-8");return res.end(JSON.stringify({error:"UNAUTHORIZED"}));}
  try {
    const file=fs.readFileSync(path.join(process.cwd(),"private","status.json"));
    JSON.parse(file.toString("utf8"));
    res.statusCode=200;res.setHeader("Content-Type","application/json; charset=utf-8");res.setHeader("Content-Length",file.length);res.end(file);
  } catch {
    res.statusCode=503;res.setHeader("Content-Type","application/json; charset=utf-8");res.end(JSON.stringify({error:"STATUS_UNAVAILABLE"}));
  }
};
