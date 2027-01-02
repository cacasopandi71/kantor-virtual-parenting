import test from "node:test";
import assert from "node:assert/strict";
import { CAMERA_MOVEMENTS, getSceneCameraFrame } from "../remotion/engine/camera_profiles.mjs";

test("exposes static, push, pull, and horizontal pan camera presets", () => {
  assert.deepEqual([...CAMERA_MOVEMENTS], ["static", "push-in", "pull-out", "pan-left", "pan-right"]);
});

test("static camera is neutral and legacy-safe", () => {
  assert.deepEqual(getSceneCameraFrame("static", 0, 150), { transform: "none", progress: 1 });
});

test("push-in and pull-out ease between bounded scales", () => {
  const pushStart = getSceneCameraFrame("push-in", 0, 150, 1);
  const pushEnd = getSceneCameraFrame("push-in", 149, 150, 1);
  const pullStart = getSceneCameraFrame("pull-out", 0, 150, 1);
  const pullEnd = getSceneCameraFrame("pull-out", 149, 150, 1);
  assert.equal(pushStart.transform, "scale(1.00000)");
  assert.ok(Number(pushEnd.transform.match(/[\d.]+/)[0]) > 1);
  assert.ok(Number(pullStart.transform.match(/[\d.]+/)[0]) > Number(pullEnd.transform.match(/[\d.]+/)[0]));
  assert.equal(pullEnd.transform, "scale(1.00000)");
});

test("pan directions remain subtle and settle symmetrically", () => {
  const leftStart = getSceneCameraFrame("pan-left", 0, 120, 1);
  const leftEnd = getSceneCameraFrame("pan-left", 119, 120, 1);
  const rightStart = getSceneCameraFrame("pan-right", 0, 120, 1);
  const rightEnd = getSceneCameraFrame("pan-right", 119, 120, 1);
  assert.ok(leftStart.transform.startsWith("translateX(24.000px)"));
  assert.ok(leftEnd.transform.startsWith("translateX(-24.000px)"));
  assert.ok(rightStart.transform.startsWith("translateX(-24.000px)"));
  assert.ok(rightEnd.transform.startsWith("translateX(24.000px)"));
});

test("intensity is clamped and invalid inputs remain finite", () => {
  assert.equal(getSceneCameraFrame("push-in", 0, 100, 0).transform, "none");
  assert.equal(getSceneCameraFrame("push-in", 99, 100, 9).transform, getSceneCameraFrame("push-in", 99, 100, 1).transform);
  assert.deepEqual(getSceneCameraFrame("unknown", Number.NaN, Number.NaN, Number.NaN), { transform: "none", progress: 1 });
  assert.ok(Number.isFinite(getSceneCameraFrame("pan-left", Number.NaN, 80).progress));
});

test("camera motion is deterministic and bounded to the scene timeline", () => {
  const a = getSceneCameraFrame("push-in", 50, 100, 0.7);
  const b = getSceneCameraFrame("push-in", 50, 100, 0.7);
  assert.deepEqual(a, b);
  assert.equal(getSceneCameraFrame("push-in", 500, 100, 0.7).transform, getSceneCameraFrame("push-in", 99, 100, 0.7).transform);
});
