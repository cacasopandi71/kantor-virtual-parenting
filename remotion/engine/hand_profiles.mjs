const clamp = (value, min, max) => Math.max(min, Math.min(max, value));
export function getGripHandProfile(grip = 0, handRotation = 0) {
  const amount = clamp(Number.isFinite(grip) ? grip : 0, 0, 1);
  const rotation = clamp(Number.isFinite(handRotation) ? handRotation : 0, -24, 24);
  return {
    curl: amount * 0.88,
    thumbOpposition: amount,
    fingerSpread: (1 - amount) * 0.42,
    fingerLength: 7.2 + amount * 1.4,
    fingerWidth: 1.9 + amount * 0.35,
    palmWidth: 6.4 + amount * 0.8,
    palmHeight: 4.8 + amount * 0.5,
    pinchGap: 3.8 * (1 - amount),
    palmScale: 0.92 + amount * 0.12,
    rotation,
    contact: amount >= 0.18
  };
}
