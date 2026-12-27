import test from "node:test";
import assert from "node:assert/strict";
import { buildArgs, LOUDNORM_FILTER } from "./normalize_remotion_audio.mjs";

test("preserves video stream and applies production loudnorm target to mixed audio", () => {
  const args = buildArgs("out/raw.mp4", "out/normalized.mp4");
  assert.deepEqual(args.slice(0, 5), ["-y", "-hide_banner", "-i", "out/raw.mp4", "-map"]);
  assert.ok(args.includes("0:v:0"));
  assert.ok(args.includes("0:a:0"));
  assert.ok(args.includes("-c:v") && args[args.indexOf("-c:v") + 1] === "copy");
  assert.ok(args.includes("-af") && args[args.indexOf("-af") + 1] === LOUDNORM_FILTER);
  assert.ok(args.includes("-b:a") && args[args.indexOf("-b:a") + 1] === "128k");
  assert.ok(args.includes("-ar") && args[args.indexOf("-ar") + 1] === "48000");
  assert.equal(args.at(-1), "out/normalized.mp4");
});

test("rejects missing paths, same input/output, and non-MP4 paths", () => {
  assert.throws(() => buildArgs("", "out/final.mp4"), /Usage/);
  assert.throws(() => buildArgs("out/a.mp4", "out/a.mp4"), /different files/);
  assert.throws(() => buildArgs("out/a.mov", "out/b.mp4"), /\.mp4/);
  assert.throws(() => buildArgs("out/a.mp4", "out/b.mov"), /\.mp4/);
});
