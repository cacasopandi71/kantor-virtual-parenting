export const VISUAL_FOCUS_TARGETS = Object.freeze(["balanced", "action", "child", "parent", "teacher"]);
export const CHARACTER_DEPTHS = Object.freeze(["background", "midground", "foreground"]);

const clamp = (n, min, max) => Math.max(min, Math.min(max, n));

export function resolveVisualFocusTarget(target, characters = []) {
  if (!VISUAL_FOCUS_TARGETS.includes(target)) return "balanced";
  if (target === "balanced" || target === "action") return target;
  return characters.some(character => character?.role === target) ? target : "balanced";
}

export function getVisualFocusStyle(target, entity, intensity = 0.55) {
  const strength = Number.isFinite(intensity) ? clamp(intensity, 0, 1) : 0.55;
  if (!VISUAL_FOCUS_TARGETS.includes(target) || target === "balanced" || strength === 0) {
    return { opacity: 1, transform: "scale(1)", filter: "brightness(1)" };
  }
  const focused = target === entity;
  if (focused) return {
    opacity: 1,
    transform: `scale(${(1 + 0.035 * strength).toFixed(4)})`,
    filter: `brightness(${(1 + 0.08 * strength).toFixed(4)})`
  };
  return {
    opacity: Number((1 - 0.2 * strength).toFixed(4)),
    transform: "scale(1)",
    filter: `brightness(${(1 - 0.06 * strength).toFixed(4)})`
  };
}

export function getDepthLayerStyle(depth = "midground") {
  if (depth === "background") return { zIndex: 0, opacity: 0.86, filter: "saturate(0.92)" };
  if (depth === "foreground") return { zIndex: 3, opacity: 1, filter: "drop-shadow(0 7px 8px rgba(24,61,53,0.14))" };
  return { zIndex: 2, opacity: 1, filter: "none" };
}
