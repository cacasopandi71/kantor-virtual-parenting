import auth from "../_lib/auth.cjs";
const { SESSION_COOKIE, clearCookie, redirect, securityHeaders } = auth;
export default function handler(req,res) {
  securityHeaders(res);
  if(req.method!=="GET"){res.statusCode=405;res.setHeader("Allow","GET");return res.end("Method Not Allowed");}
  clearCookie(res,SESSION_COOKIE);
  return redirect(res,"/login");
}
