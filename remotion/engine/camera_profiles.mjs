export const CAMERA_MOVEMENTS = Object.freeze(["static", "push-in", "pull-out", "pan-left", "pan-right"]);

const clamp = (value, min, max) => Math.max(min, Math.min(max, value));
const smoothstep = (value) => value * value * (3 - 2 * value);

/**
 * Pure scene-local camera framing. The returned transform is applied only to
 * the clipped stage, keeping the title and captions stable and readable.
 */
export function getSceneCameraFrame(type, frame, sceneDurationFrames, intensity = 0.6) {
  const duration = Number.isFinite(sceneDurationFrames)
    ? Math.max(1, Math.floor(sceneDurationFrames))
    : 1;
  const safeFrame = Number.isFinite(frame) ? clamp(frame, 0, duration - 1) : 0;
  const strength = Number.isFinite(intensity) ? clamp(intensity, 0, 1) : 0.6;
  if (!CAMERA_MOVEMENTS.includes(type) || type === "static" || duration <= 1 || strength === 0) {
    return { transform: "none", progress: 1 };
  }

  const linear = duration <= 1 ? 1 : safeFrame / (duration - 1);
  const progress = smoothstep(linear);
  const zoom = 0.045 * strength;
  const pan = 24 * strength;

  if (type === "push-in") {
    return { transform: `scale(${(1 + zoom * progress).toFixed(5)})`, progress };
  }
  if (type === "pull-out") {
    return { transform: `scale(${(1 + zoom * (1 - progress)).toFixed(5)})`, progress };
  }
  const direction = type === "pan-left" ? -1 : 1;
  const offset = direction * pan * (progress - 0.5) * 2;
  return { transform: `translateX(${offset.toFixed(3)}px)`, progress };
}
