import fs from "node:fs";
import path from "node:path";
import auth from "./_lib/auth.cjs";
import projectManifestQueue from "./_lib/manifest-queue.cjs";
const { session, securityHeaders }=auth;
export default function handler(req,res){
  securityHeaders(res);
  if(req.method!=="GET"){res.statusCode=405;res.setHeader("Allow","GET");return res.end("Method Not Allowed");}
  let current; try { current=session(req); } catch { res.statusCode=503;res.setHeader("Content-Type","application/json; charset=utf-8");return res.end(JSON.stringify({error:"AUTH_NOT_CONFIGURED"})); }
  if(!current){res.statusCode=401;res.setHeader("Content-Type","application/json; charset=utf-8");return res.end(JSON.stringify({error:"UNAUTHORIZED"}));}
  try {
    const file=fs.readFileSync(path.join(process.cwd(),"private","status.json"));
    const snapshot=projectManifestQueue(JSON.parse(file.toString("utf8")),process.cwd());
    const body=Buffer.from(JSON.stringify(snapshot));
    res.statusCode=200;res.setHeader("Content-Type","application/json; charset=utf-8");res.setHeader("Content-Length",body.length);res.end(body);
  } catch {
    res.statusCode=503;res.setHeader("Content-Type","application/json; charset=utf-8");res.end(JSON.stringify({error:"STATUS_UNAVAILABLE"}));
  }
}
