const clamp01 = (value) => Math.max(0, Math.min(1, value));
const lerp = (a, b, t) => a + (b - a) * clamp01(t);
const smoothstep = (t) => { const v=clamp01(t); return v*v*(3-2*v); };

export const getSleeveInsertionPose = (frame) => {
  const f = Math.max(0, frame);
  let phase, handX, insertion;
  if (f < 24) {
    phase = "approach"; handX = lerp(430, 466, f / 24); insertion = 0;
  } else if (f < 42) {
    phase = "contact"; handX = 466; insertion = 0;
  } else if (f < 96) {
    phase = "insert"; insertion = smoothstep((f - 42) / 54); handX = lerp(466, 520, insertion);
  } else {
    phase = "settle"; insertion = 1; handX = 520 + Math.sin((f - 96) / 12) * 1.2;
  }
  const elbowX = lerp(430, 450, clamp01((handX - 430) / 90));
  const elbowY = lerp(330, 318, clamp01((handX - 462) / 96));
  const fabricPull = phase === "contact" ? 0.18 : smoothstep(insertion) * 1.0;
  const sleeveFold = phase === "contact" ? 0.25 : smoothstep(insertion) * 0.85;
  const occlusion = smoothstep((insertion - 0.12) / 0.88);
  return {
    phase, handX, handY: 296 + Math.sin(f / 10) * (phase === "settle" ? 1 : 2),
    elbowX, elbowY, insertion, contact: f >= 24, occlusion,
    wristAngle: lerp(-8, 9, insertion),
    fingerSpread: lerp(7, 2, insertion),
    fingerCurl: smoothstep((insertion - 0.35) / 0.65),
    fabricPull, sleeveFold,
    cuffCompression: smoothstep((insertion - 0.18) / 0.82),
  };
};
