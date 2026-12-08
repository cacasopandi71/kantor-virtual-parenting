import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";

const root = process.cwd();
const config = JSON.parse(fs.readFileSync(path.join(root, "vercel.json"), "utf8"));

test("CEO status function bundles the private snapshot and current manifests", () => {
  const includeFiles = config.functions?.["api/ceo-status.mjs"]?.includeFiles;
  assert.equal(
    includeFiles,
    "{private/status.json,state/manifests/*.json}",
    "the CEO status function must bundle both its snapshot and every direct manifest using one Vercel glob"
  );
  const manifestDir = path.join(root, "state", "manifests");
  assert.ok(fs.statSync(manifestDir).isDirectory(), "manifest directory must exist");
  const manifests = fs.readdirSync(manifestDir).filter((name) => name.endsWith(".json"));
  assert.ok(manifests.length > 0, "repository should contain manifest fixtures/data");
});
