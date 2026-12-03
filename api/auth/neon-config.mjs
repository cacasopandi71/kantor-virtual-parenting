import neon from "../_lib/neon-auth.cjs";
const { configuration } = neon;

export default function handler(req, res) {
  res.setHeader("Cache-Control", "no-store, private");
  res.setHeader("X-Content-Type-Options", "nosniff");
  res.setHeader("Referrer-Policy", "no-referrer");
  if (req.method !== "GET") { res.statusCode = 405; res.setHeader("Allow", "GET"); return res.end(); }
  if (process.env.VERCEL_ENV !== "preview") { res.statusCode = 404; return res.end(); }
  try {
    const { baseUrl } = configuration();
    res.statusCode = 200;
    res.setHeader("Content-Type", "application/json; charset=utf-8");
    return res.end(JSON.stringify({ authUrl: baseUrl, provider: "google" }));
  } catch {
    res.statusCode = 503;
    res.setHeader("Content-Type", "application/json; charset=utf-8");
    return res.end(JSON.stringify({ error: "NEON_AUTH_NOT_CONFIGURED" }));
  }
}
