import test from "node:test";
import assert from "node:assert/strict";
import { validateMediaProps } from "./validate_remotion_media_props.mjs";

const valid = {
  title: "Uji lokal",
  sceneDurationFrames: 90,
  music: "music.wav",
  scenes: [{ footage: "footage-0.mp4", narration: "narration-0.wav", label: "Adegan", caption: "Teks uji" }]
};

test("accepts local media filenames", () => assert.deepEqual(validateMediaProps(valid), []));
test("rejects traversal and remote URLs", () => {
  const errors = validateMediaProps({ ...valid, music: "../music.wav", scenes: [{ ...valid.scenes[0], footage: "https://example.com/a.mp4" }] });
  assert.ok(errors.some(x => x.includes("music")));
  assert.ok(errors.some(x => x.includes("footage")));
});
test("rejects unknown keys and invalid duration", () => {
  const errors = validateMediaProps({ ...valid, extra: true, sceneDurationFrames: 181 });
  assert.ok(errors.some(x => x.includes("unknown property")));
  assert.ok(errors.some(x => x.includes("sceneDurationFrames")));
});
test("rejects missing narration", () => {
  const errors = validateMediaProps({ ...valid, scenes: [{ footage: "footage-0.mp4", label: "Adegan", caption: "Teks" }] });
  assert.ok(errors.some(x => x.includes("narration")));
});
