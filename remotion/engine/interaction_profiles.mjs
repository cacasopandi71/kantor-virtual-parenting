const kinds = ["reach", "hold", "point", "assist", "place"];
const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
const smooth = value => { const t = clamp(value, 0, 1); return t * t * (3 - 2 * t); };
const mix = (a, b, t) => a + (b - a) * t;
const handAt = (actor, target, t) => {
  const direction = target.x < actor.x ? -1 : 1;
  const start = { x: actor.x + direction * 7, y: actor.y - 3 };
  const end = { x: target.x - direction * 1.5, y: target.y + 1 };
  const eased = smooth(t);
  return { x: mix(start.x, end.x, eased), y: mix(start.y, end.y, eased), side: direction };
};
export function getInteractionFrame(kind, frame, progress = 1, actor, target) {
  if (!kinds.includes(kind)) return null;
  const safe = clamp(Number.isFinite(progress) ? progress : 1, 0, 1);
  const pulse = (Math.sin(frame / 8) + 1) / 2;
  const base = { progress: safe, pulse, opacity: 0.2 + safe * 0.38 + pulse * 0.1, dashOffset: -(frame % 24), contact: safe >= 0.42, handX: undefined, handY: undefined, handLocalX: undefined, handLocalY: undefined, handSide: undefined, propX: undefined, propY: undefined, attached: false, released: false, phase: "approach" };
  if (!actor || !target) return base;
  const direction = target.x < actor.x ? -1 : 1;
  let hand, prop = { x: target.x, y: target.y }, attached = false, released = false;
  if (kind === "reach" || kind === "point" || kind === "assist") {
    hand = handAt(actor, target, safe / 0.52);
  } else {
    const approachEnd = kind === "place" ? 0.36 : 0.4;
    const contactHand = handAt(actor, target, 1);
    const carry = { x: clamp(actor.x + direction * 13, 3, 97), y: clamp(actor.y + 5, 4, 96) };
    if (safe < approachEnd) hand = handAt(actor, target, safe / approachEnd);
    else if (kind === "hold") {
      const carryT = smooth((safe - 0.48) / 0.42);
      hand = { x: mix(contactHand.x, carry.x, carryT), y: mix(contactHand.y, carry.y, carryT), side: direction };
      attached = safe >= 0.44;
      if (attached) prop = { x: hand.x, y: hand.y + 1 };
    } else {
      const liftT = smooth((safe - 0.36) / 0.34), lowerT = smooth((safe - 0.7) / 0.24);
      const lifted = { x: mix(contactHand.x, carry.x, liftT), y: mix(contactHand.y, carry.y - 5, liftT) };
      const landing = { x: carry.x, y: carry.y + 2 };
      hand = { x: mix(lifted.x, landing.x, lowerT), y: mix(lifted.y, landing.y, lowerT), side: direction };
      attached = safe >= 0.42 && safe < 0.94;
      released = safe >= 0.94;
      if (attached) prop = { x: hand.x, y: hand.y + 1 };
      else if (released) prop = landing;
    }
  }
  const localX = clamp((hand.x - actor.x) * 10.7, -118, 118);
  const localY = clamp((hand.y - actor.y) * 3.4 + 20, -118, 90);
  return { ...base, handX: hand.x, handY: hand.y, handLocalX: localX, handLocalY: localY, handSide: hand.side, propX: prop.x, propY: prop.y, attached, released, phase: safe < 0.42 ? "approach" : safe < 0.55 ? "contact" : safe < 0.94 ? "transfer" : "release" };
}
export function resolveInteractionTarget(interaction, characters, props) {
  if (!interaction || !Array.isArray(characters) || !Array.isArray(props)) return null;
  const actor = characters.find(item => item.id === interaction.actorId);
  const target = (interaction.targetType === "prop" ? props : characters).find(item => item.id === interaction.targetId);
  if (!actor || !target) return null;
  return { actor: { x: actor.x, y: actor.y }, target: { x: target.x, y: target.y } };
}