"use strict";
const { SESSION_COOKIE, clearCookie, redirect, securityHeaders } = require("../_lib/auth");
module.exports = function handler(req,res) {
  securityHeaders(res);
  if(req.method!=="GET"){res.statusCode=405;res.setHeader("Allow","GET");return res.end("Method Not Allowed");}
  clearCookie(res,SESSION_COOKIE);
  return redirect(res,"/login");
};
