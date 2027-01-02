const clamp01 = (value) => Math.max(0, Math.min(1, value));
const lerp = (a, b, t) => a + (b - a) * clamp01(t);

export const getSleeveInsertionPose = (frame) => {
  const f = Math.max(0, frame);
  let phase, handX, insertion;
  if (f < 24) {
    phase = "approach"; handX = lerp(430, 466, f / 24); insertion = 0;
  } else if (f < 42) {
    phase = "contact"; handX = 466; insertion = 0;
  } else if (f < 96) {
    phase = "insert"; insertion = clamp01((f - 42) / 54); handX = lerp(466, 520, insertion);
  } else {
    phase = "settle"; insertion = 1; handX = 520 + Math.sin((f - 96) / 12) * 1.2;
  }
  const elbowX = lerp(430, 450, clamp01((handX - 430) / 90));
  const elbowY = lerp(330, 318, clamp01((handX - 462) / 96));
  return {
    phase, handX, handY: 296 + Math.sin(f / 10) * (phase === "settle" ? 1 : 2),
    elbowX, elbowY, insertion, contact: f >= 24,
    occlusion: clamp01((insertion - 0.2) / 0.8),
  };
};
