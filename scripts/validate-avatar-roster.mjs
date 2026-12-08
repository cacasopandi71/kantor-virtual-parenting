#!/usr/bin/env node
/**
 * Validate the employee-to-avatar roster without allowing one GLB to be
 * silently reused for multiple employees.
 */
import { readFile, access } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { dirname, resolve } from "node:path";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const rosterPath = resolve(root, "public/js/avatar-roster.js");
const source = await readFile(rosterPath, "utf8");
const match = source.match(/export\\s+const\\s+AVATAR_ROSTER\\s*=\\s*(\\[[\\s\\S]*?\\]);/);
if (!match) throw new Error("AVATAR_ROSTER export not found or not a literal array");

const roster = Function(`"use strict"; return (${match[1]});`)();
const expected = [
  "manajer","peneliti","penulis","penjaga","sutradara","lisensi",
  "pengisi_suara","editor","arsip","ceo","publisher","analis"
];
const failures = [];
const warnings = [];
const ids = roster.map((entry) => entry.id);
if (roster.length !== expected.length) failures.push(`expected 12 roster entries, found ${roster.length}`);
for (const id of expected) if (!ids.includes(id)) failures.push(`missing employee role: ${id}`);
for (const id of ids) if (ids.filter((candidate) => candidate === id).length > 1) failures.push(`duplicate employee role: ${id}`);

const assigned = roster.filter((entry) => entry.asset);
const paths = assigned.map((entry) => entry.asset);
for (const path of paths) {
  if (paths.filter((candidate) => candidate === path).length > 1) failures.push(`asset reused by multiple employees: ${path}`);
  if (!path.startsWith("/assets/avatars/") || !path.endsWith(".glb")) failures.push(`invalid avatar asset path: ${path}`);
  try { await access(resolve(root, `public${path.replace(/^\\//, "/")}`)); }
  catch { failures.push(`assigned avatar asset does not exist: ${path}`); }
}
const missing = roster.filter((entry) => !entry.asset);
if (missing.length) warnings.push(`${missing.length} of 12 employees still need distinct human-realistic GLB assets: ${missing.map((entry) => entry.id).join(", ")}`);

console.log(`Avatar roster: ${roster.length} employees; ${assigned.length} unique GLB assets; ${missing.length} pending assets.`);
for (const warning of warnings) console.warn(`WARN: ${warning}`);
for (const failure of failures) console.error(`FAIL: ${failure}`);
if (failures.length) process.exitCode = 1;
else console.log("PASS: roster roles and unique asset assignments are valid.");
