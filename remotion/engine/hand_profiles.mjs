const clamp = (value, min, max) => Math.max(min, Math.min(max, value));
export function getGripHandProfile(grip = 0, handRotation = 0) {
  const amount = clamp(Number.isFinite(grip) ? grip : 0, 0, 1);
  const rotation = clamp(Number.isFinite(handRotation) ? handRotation : 0, -24, 24);
  return {
    curl: amount * 0.88,
    thumbOpposition: amount,
    fingerSpread: (1 - amount) * 0.42,
    palmScale: 0.92 + amount * 0.12,
    rotation,
    contact: amount >= 0.18
  };
}
