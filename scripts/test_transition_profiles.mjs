import test from "node:test";
import assert from "node:assert/strict";
import { getSceneTransitionFrame, SCENE_TRANSITIONS } from "../remotion/engine/transition_profiles.mjs";

test("exposes the supported deterministic scene transitions", () => {
  assert.deepEqual([...SCENE_TRANSITIONS], ["cut", "fade", "slide-left", "slide-right", "zoom"]);
});

test("cut is immediate and has no visual transform", () => {
  assert.deepEqual(getSceneTransitionFrame("cut", 0, 18), { opacity: 1, transform: "none", progress: 1 });
});

test("fade and zoom progress from hidden/small to fully visible", () => {
  const startFade = getSceneTransitionFrame("fade", 0, 18);
  const endFade = getSceneTransitionFrame("fade", 17, 18);
  assert.ok(startFade.opacity > 0 && startFade.opacity < endFade.opacity);
  assert.equal(endFade.opacity, 1);
  const startZoom = getSceneTransitionFrame("zoom", 0, 18);
  const endZoom = getSceneTransitionFrame("zoom", 17, 18);
  assert.ok(startZoom.transform.includes("scale(0.96"));
  assert.equal(endZoom.transform, "scale(1)");
});

test("slide directions start offset and settle at zero", () => {
  assert.match(getSceneTransitionFrame("slide-left", 0, 18).transform, /translateX\(\d+px\)/);
  assert.equal(getSceneTransitionFrame("slide-left", 17, 18).transform, "translateX(0px)");
  assert.equal(getSceneTransitionFrame("slide-right", 17, 18).transform, "translateX(0px)");
});

test("unknown types and invalid frame inputs safely fall back", () => {
  assert.deepEqual(getSceneTransitionFrame("unknown", Number.NaN), { opacity: 1, transform: "none", progress: 1 });
  const frame = getSceneTransitionFrame("fade", Number.NaN, Number.NaN);
  assert.ok(Number.isFinite(frame.opacity));
  assert.ok(frame.opacity > 0 && frame.opacity <= 1);
});

test("duration is clamped to a safe range", () => {
  assert.equal(getSceneTransitionFrame("fade", 29, 99).opacity, 1);
  assert.ok(getSceneTransitionFrame("fade", 0, -5).opacity > 0);
});
