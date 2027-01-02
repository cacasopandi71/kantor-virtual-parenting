export const SCENE_TRANSITIONS = Object.freeze(["cut", "fade", "slide-left", "slide-right", "zoom"]);

const clamp01 = (value) => Math.max(0, Math.min(1, value));

/**
 * Deterministic entrance transition for one scene. The transition is local to
 * the scene and does not change timeline duration or require overlapping clips.
 */
export function getSceneTransitionFrame(type, frame, durationFrames = 18) {
  const safeFrame = Number.isFinite(frame) ? Math.max(0, frame) : 0;
  const safeDuration = Number.isFinite(durationFrames)
    ? Math.max(1, Math.min(30, Math.floor(durationFrames)))
    : 18;

  if (!SCENE_TRANSITIONS.includes(type) || type === "cut") {
    return { opacity: 1, transform: "none", progress: 1 };
  }

  const progress = clamp01((safeFrame + 1) / safeDuration);
  if (type === "fade") {
    return { opacity: progress, transform: "none", progress };
  }
  if (type === "slide-left") {
    return { opacity: 1, transform: `translateX(${(1 - progress) * 72}px)`, progress };
  }
  if (type === "slide-right") {
    return { opacity: 1, transform: `translateX(${(progress - 1) * 72}px)`, progress };
  }
  return {
    opacity: progress,
    transform: `scale(${0.96 + progress * 0.04})`,
    progress,
  };
}
