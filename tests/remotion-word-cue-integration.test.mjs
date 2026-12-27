import test from "node:test";
import assert from "node:assert/strict";
import { buildTimedProps, validateTimedCues } from "../scripts/create_remotion_timed_props.mjs";

const base = {
  title: "Tes subtitle",
  music: "music.mp3",
  scenes: [{
    footage: "scene-01.mp4",
    narration: "narration-01.mp3",
    narrationText: "Teks fallback tidak dipakai jika cue tersedia.",
    cues: [
      { text: "Ajak anak", startFrame: 0, durationFrames: 24 },
      { text: "memilih pakaian.", startFrame: 25, durationFrames: 20 }
    ]
  }]
};

test("buildTimedProps preserves supplied measured word-boundary cues", () => {
  const props = buildTimedProps(base, [2]);
  assert.deepEqual(props.scenes[0].cues, base.scenes[0].cues);
  assert.equal(props.scenes[0].narrationFrames, 60);
});

test("buildTimedProps rejects cues extending beyond narration audio", () => {
  const manifest = structuredClone(base);
  manifest.scenes[0].cues[1].startFrame = 55;
  manifest.scenes[0].cues[1].durationFrames = 10;
  assert.throws(() => buildTimedProps(manifest, [2]), /out-of-range/);
});

test("buildTimedProps retains estimated fallback for legacy test manifests", () => {
  const manifest = structuredClone(base);
  delete manifest.scenes[0].cues;
  const props = buildTimedProps(manifest, [2]);
  assert.equal(props.scenes[0].cues.length, 1);
  assert.match(props.scenes[0].cues[0].text, /Teks fallback/);
});

test("validateTimedCues rejects non-monotonic start frames", () => {
  assert.throws(() => validateTimedCues([
    { text: "dua", startFrame: 20, durationFrames: 5 },
    { text: "satu", startFrame: 10, durationFrames: 5 }
  ], 60), /out-of-range/);
});
