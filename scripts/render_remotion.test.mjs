import test from "node:test";
import assert from "node:assert/strict";
import { mkdtemp, writeFile, rm } from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const script = path.join(path.dirname(fileURLToPath(import.meta.url)), "render_remotion.mjs");

async function fixture(t) {
  const dir = await mkdtemp(path.join(os.tmpdir(), "albiruni-remotion-cli-"));
  t.after(() => rm(dir, { recursive: true, force: true }));
  return {
    dir,
    run: (...args) => spawnSync(process.execPath, [script, ...args], { encoding: "utf8" })
  };
}

test("prints usage and exits 2 when arguments are missing", async (t) => {
  const f = await fixture(t);
  const result = f.run();
  assert.equal(result.status, 2);
  assert.match(result.stderr, /Usage:/);
});

test("rejects an input file that is not JSON", async (t) => {
  const f = await fixture(t);
  const input = path.join(f.dir, "props.txt");
  const output = path.join(f.dir, "video.mp4");
  await writeFile(input, "not json");
  const result = f.run(input, output);
  assert.equal(result.status, 2);
  assert.match(result.stderr, /Input must be a .json props file/);
});

test("rejects an output file that is not MP4", async (t) => {
  const f = await fixture(t);
  const input = path.join(f.dir, "props.json");
  await writeFile(input, "{}");
  const result = f.run(input, path.join(f.dir, "video.mov"));
  assert.equal(result.status, 2);
  assert.match(result.stderr, /Output must use the .mp4 extension/);
});

test("reports malformed JSON without starting Remotion", async (t) => {
  const f = await fixture(t);
  const input = path.join(f.dir, "props.json");
  const output = path.join(f.dir, "out", "video.mp4");
  await writeFile(input, "{broken");
  const result = f.run(input, output);
  assert.equal(result.status, 1);
  assert.match(result.stderr, /Cannot read props JSON/);
});

test("rejects invalid props before creating output directories", async (t) => {
  const f = await fixture(t);
  const input = path.join(f.dir, "props.json");
  const output = path.join(f.dir, "not-created", "video.mp4");
  await writeFile(input, JSON.stringify({
    title: "Judul",
    subtitle: "Subjudul",
    sceneDurationFrames: 60,
    scenes: [{ label: "Adegan", caption: "Isi" }]
  }));
  const result = f.run(input, output);
  assert.equal(result.status, 1);
  assert.match(result.stderr, /sceneDurationFrames must be an integer from 90 to 180/);
  assert.match(result.stderr, /Invalid Remotion props/);
});
