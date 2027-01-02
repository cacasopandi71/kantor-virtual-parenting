const clamp01 = (value) => Math.max(0, Math.min(1, value));
const lerp = (a, b, t) => a + (b - a) * clamp01(t);
const smoothstep = (t) => { const v=clamp01(t); return v*v*(3-2*v); };

export const getSleeveInsertionPose = (frame) => {
  const f = Math.max(0, frame);
  let phase, insertion, handX;
  if (f < 24) {
    phase = "approach";
    insertion = 0;
    handX = lerp(430, 466, f / 24);
  } else if (f < 42) {
    phase = "contact";
    insertion = 0;
    handX = 466;
  } else if (f < 96) {
    phase = "insert";
    insertion = smoothstep((f - 42) / 54);
    handX = lerp(466, 520, insertion);
  } else {
    phase = "settle";
    insertion = 1;
    handX = 520 + Math.sin((f - 96) / 12) * 1.2;
  }

  // The elbow leads the hand, then flexes as the wrist aligns with the cuff.
  const reach = clamp01((handX - 430) / 90);
  const elbowFlex = Math.sin(Math.PI * insertion);
  const elbowX = lerp(430, 448, reach) - elbowFlex * 5;
  const elbowY = lerp(330, 318, reach) + elbowFlex * 9;
  const handY = 296 + Math.sin(f / 10) * (phase === "settle" ? 1 : 2) + elbowFlex * 2;
  const wristAngle = lerp(-8, 11, insertion) - elbowFlex * 7;
  const fingerSpread = lerp(7, 1.8, insertion);
  const fingerCurl = smoothstep((insertion - 0.22) / 0.72);
  const gripClosure = phase === "contact" ? 0.12 : smoothstep((insertion - 0.12) / 0.72);
  const thumbOpposition = smoothstep((insertion - 0.18) / 0.68);
  const palmCompression = gripClosure * 0.72;
  const fabricPull = phase === "contact" ? 0.18 : insertion;
  const sleeveFold = phase === "contact" ? 0.25 : insertion * 0.85;
  const fabricTwist = Math.sin(insertion * Math.PI) * 0.65;
  const sleeveStretch = smoothstep((insertion - 0.08) / 0.82);
  const occlusion = smoothstep((insertion - 0.12) / 0.88);
  const cuffCompression = smoothstep((insertion - 0.18) / 0.82);

  return {
    phase, handX, handY, elbowX, elbowY, insertion,
    contact: f >= 24, occlusion, wristAngle, fingerSpread, fingerCurl,
    elbowFlex, gripClosure, thumbOpposition, palmCompression,
    fabricPull, sleeveFold, fabricTwist, sleeveStretch, cuffCompression,
  };
};
