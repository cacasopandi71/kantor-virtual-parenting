const MOTION_PROFILES = {
  "gentle-breathe": { bob: 0.35, bobPeriod: 92, headTilt: 0.18, headPeriod: 150, breath: 0.012, arm: 0.18 },
  "contained-shift": { bob: 0.55, bobPeriod: 43, headTilt: 0.12, headPeriod: 67, breath: 0.006, arm: 0.35 },
  "gentle-sway": { bob: 0.75, bobPeriod: 78, headTilt: 0.48, headPeriod: 96, breath: 0.009, arm: 0.24 },
  "small-shift": { bob: 0.42, bobPeriod: 58, headTilt: 0.2, headPeriod: 73, breath: 0.006, arm: 0.3 },
  "gentle-rise": { bob: 0.55, bobPeriod: 105, headTilt: 0.16, headPeriod: 132, breath: 0.014, arm: 0.18 },
  "attentive-tilt": { bob: 0.28, bobPeriod: 86, headTilt: 0.9, headPeriod: 118, breath: 0.008, arm: 0.12 },
  "restrained-shift": { bob: 0.22, bobPeriod: 51, headTilt: 0.1, headPeriod: 84, breath: 0.004, arm: 0.12 }
};

const finiteFrame = (frame) => Number.isFinite(frame) ? Math.max(0, frame) : 0;
const wave = (frame, period, phase = 0) => Math.sin(((frame + phase) / period) * Math.PI * 2);

export function getCharacterMotionFrame(motion, frame, phase = 0) {
  const profile = MOTION_PROFILES[motion] ?? MOTION_PROFILES["gentle-breathe"];
  const safeFrame = finiteFrame(frame);
  const safePhase = Number.isFinite(phase) ? phase : 0;
  const blinkPhase = (Math.floor(safeFrame + safePhase) % 113 + 113) % 113;
  const blinkScale = blinkPhase < 3 ? [0.42, 0.08, 0.42][blinkPhase] : 1;

  return {
    bob: wave(safeFrame, profile.bobPeriod, safePhase) * profile.bob,
    headTilt: wave(safeFrame, profile.headPeriod, safePhase) * profile.headTilt,
    breathScale: 1 + wave(safeFrame, 96, safePhase) * profile.breath,
    blinkScale,
    armOffset: wave(safeFrame, profile.bobPeriod * 1.3, safePhase) * profile.arm
  };
}

export const SUPPORTED_CHARACTER_MOTIONS = Object.freeze(Object.keys(MOTION_PROFILES));
