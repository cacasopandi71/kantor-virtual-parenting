import test from "node:test";
import assert from "node:assert/strict";
import { CHARACTER_DEPTHS, VISUAL_FOCUS_TARGETS, getDepthLayerStyle, getVisualFocusStyle, resolveVisualFocusTarget } from "../remotion/engine/focus_profiles.mjs";

test("declares supported focus targets and depth levels", () => {
  assert.deepEqual([...VISUAL_FOCUS_TARGETS], ["balanced", "action", "child", "parent", "teacher"]);
  assert.deepEqual([...CHARACTER_DEPTHS], ["background", "midground", "foreground"]);
});
test("balanced focus leaves all entities unchanged", () => {
  assert.deepEqual(getVisualFocusStyle("balanced", "child"), { opacity: 1, transform: "scale(1)", filter: "brightness(1)" });
});
test("selected entity is emphasized while other entities remain visible", () => {
  const focused = getVisualFocusStyle("child", "child", 0.8);
  const other = getVisualFocusStyle("child", "parent", 0.8);
  assert.equal(focused.opacity, 1);
  assert.ok(focused.transform !== "scale(1)");
  assert.ok(other.opacity < 1 && other.opacity > 0.8);
});
test("action focus and zero intensity are deterministic", () => {
  assert.ok(getVisualFocusStyle("action", "action", 0.5).filter.includes("brightness"));
  assert.deepEqual(getVisualFocusStyle("parent", "parent", 0), { opacity: 1, transform: "scale(1)", filter: "brightness(1)" });
  assert.deepEqual(getVisualFocusStyle("unknown", "action"), { opacity: 1, transform: "scale(1)", filter: "brightness(1)" });
});
test("missing character focus target safely falls back to balanced", () => {
  assert.equal(resolveVisualFocusTarget("teacher", [{ role: "child" }, { role: "parent" }]), "balanced");
  assert.equal(resolveVisualFocusTarget("teacher", [{ role: "teacher" }]), "teacher");
  assert.equal(resolveVisualFocusTarget("action", []), "action");
});
test("depth levels produce stable stacking order", () => {
  assert.equal(getDepthLayerStyle("background").zIndex, 0);
  assert.ok(getDepthLayerStyle("background").zIndex < getDepthLayerStyle("midground").zIndex);
  assert.ok(getDepthLayerStyle("midground").zIndex < getDepthLayerStyle("foreground").zIndex);
  assert.equal(getDepthLayerStyle("foreground").opacity, 1);
});
