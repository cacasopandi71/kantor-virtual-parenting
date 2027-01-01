import pg from "pg";
import { attachDatabasePool } from "@neon/functions";

const { Pool } = pg;
const pool = new Pool({
  connectionString: process.env.DATABASE_URL,
  max: 2,
  connectionTimeoutMillis: 5000,
  idleTimeoutMillis: 10000,
});
attachDatabasePool(pool);

const headers = {
  "content-type": "application/json; charset=utf-8",
  "cache-control": "no-store",
  "x-content-type-options": "nosniff",
};

export default {
  async fetch(request) {
    const url = new URL(request.url);
    if (request.method !== "GET") {
      return new Response(JSON.stringify({ error: "METHOD_NOT_ALLOWED" }), {
        status: 405,
        headers: { ...headers, allow: "GET" },
      });
    }
    if (url.pathname !== "/" && url.pathname !== "/healthz") {
      return new Response(JSON.stringify({ error: "NOT_FOUND" }), {
        status: 404,
        headers,
      });
    }

    try {
      await pool.query("SELECT 1");
      return new Response(JSON.stringify({ ok: true, database: "reachable" }), {
        status: 200,
        headers,
      });
    } catch {
      return new Response(JSON.stringify({ ok: false, database: "unavailable" }), {
        status: 503,
        headers,
      });
    }
  },
};
