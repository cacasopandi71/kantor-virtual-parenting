import test from "node:test";
import assert from "node:assert/strict";
import { validateProps } from "./validate_remotion_props.mjs";

const valid = {
  title: "Judul video",
  subtitle: "Pengantar singkat",
  sceneDurationFrames: 120,
  scenes: [{ label: "Adegan satu", caption: "Keterangan adegan", layout: "card" }]
};

test("accepts a valid one-scene composition", () => {
  assert.deepEqual(validateProps(valid), []);
});

test("rejects duration outside 90–180 frames", () => {
  assert.ok(validateProps({ ...valid, sceneDurationFrames: 89 }).some(x => x.includes("sceneDurationFrames")));
});

test("rejects more than six scenes", () => {
  assert.ok(validateProps({ ...valid, scenes: Array.from({ length: 7 }, () => valid.scenes[0]) }).some(x => x.includes("1 to 6")));
});

test("rejects unknown layouts", () => {
  assert.ok(validateProps({ ...valid, scenes: [{ ...valid.scenes[0], layout: "poster" }] }).some(x => x.includes("layout")));
});

test("rejects empty captions and unknown fields", () => {
  const errors = validateProps({ ...valid, extra: true, scenes: [{ label: "A", caption: " " }] });
  assert.ok(errors.some(x => x.includes("unknown property")));
  assert.ok(errors.some(x => x.includes("caption")));
});
