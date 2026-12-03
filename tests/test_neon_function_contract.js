"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const source = fs.readFileSync(
  path.join(__dirname, "..", "neon", "functions", "dbcheck", "index.mjs"),
  "utf8",
);

test("Neon staging DB check uses injected DATABASE_URL and a read-only probe", () => {
  assert.match(source, /process\.env\.DATABASE_URL/);
  assert.match(source, /SELECT 1/);
  assert.doesNotMatch(source, /\b(INSERT|UPDATE|DELETE|CREATE|ALTER|DROP|TRUNCATE)\b/i);
});

test("Neon staging DB check limits methods and hides database errors", () => {
  assert.match(source, /request\.method !== "GET"/);
  assert.match(source, /METHOD_NOT_ALLOWED/);
  assert.match(source, /database\\s*:\\s*"unavailable"/);
  assert.doesNotMatch(source, /catch\s*\([^)]*\)\s*\{[^}]*\.message/s);
});

test("Neon staging DB check has bounded pool and connection timeout", () => {
  assert.match(source, /max:\s*2/);
  assert.match(source, /connectionTimeoutMillis:\s*5000/);
  assert.match(source, /attachDatabasePool\(pool\)/);
});
