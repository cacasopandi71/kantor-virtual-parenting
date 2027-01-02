import test from "node:test";
import assert from "node:assert/strict";
import { getCharacterMotionFrame, SUPPORTED_CHARACTER_MOTIONS } from "../remotion/engine/motion_profiles.mjs";

test("provides finite, bounded micro-motion for every emotion motion preset", () => {
  assert.equal(SUPPORTED_CHARACTER_MOTIONS.length, 7);
  for (const motion of SUPPORTED_CHARACTER_MOTIONS) {
    for (const frame of [0, 1, 15, 60, 300, 1800]) {
      const state = getCharacterMotionFrame(motion, frame, 19);
      assert.ok(Object.values(state).every(Number.isFinite), motion);
      assert.ok(Math.abs(state.bob) <= 0.76, motion);
      assert.ok(Math.abs(state.headTilt) <= 0.91, motion);
      assert.ok(state.breathScale >= 0.985 && state.breathScale <= 1.015, motion);
      assert.ok(state.blinkScale >= 0.08 && state.blinkScale <= 1, motion);
      assert.ok(Math.abs(state.armOffset) <= 0.36, motion);
    }
  }
});

test("motion output is deterministic and actor phase desynchronizes blinking", () => {
  assert.deepEqual(getCharacterMotionFrame("gentle-sway", 47, 11), getCharacterMotionFrame("gentle-sway", 47, 11));
  assert.notEqual(getCharacterMotionFrame("gentle-breathe", 95, 0).blinkScale, getCharacterMotionFrame("gentle-breathe", 95, 18).blinkScale);
});

test("unknown motion and invalid frame safely fall back to gentle breathing", () => {
  assert.deepEqual(getCharacterMotionFrame("not-a-preset", Number.NaN), getCharacterMotionFrame("gentle-breathe", 0));
});
