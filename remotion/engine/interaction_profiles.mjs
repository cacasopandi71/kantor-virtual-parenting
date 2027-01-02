const kinds = ["reach", "hold", "point", "assist", "place"];
const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
const smooth = value => { const t = clamp(value, 0, 1); return t * t * (3 - 2 * t); };
const easeMotion = value => { const t = clamp(value, 0, 1); return t * t * t * (t * (t * 6 - 15) + 10); };
const mix = (a, b, t) => a + (b - a) * t;
const handAt = (actor, target, t) => {
  const direction = target.x < actor.x ? -1 : 1;
  const raw = clamp(t, 0, 1), eased = easeMotion(raw);
  const start = { x: actor.x + direction * 7, y: actor.y - 3 };
  const end = { x: target.x - direction * 1.5, y: target.y + 1 };
  const arc = Math.sin(Math.PI * raw) * Math.min(3.2, Math.abs(end.x - start.x) * 0.045);
  return { x: mix(start.x, end.x, eased), y: mix(start.y, end.y, eased) - arc, side: direction, rotation: mix(-12 * direction, 8 * direction, eased) };
};
const localHand = (actor, hand) => ({
  handLocalX: clamp((hand.x - actor.x) * 10.7, -210, 210),
  handLocalY: clamp((hand.y - actor.y) * 4.25, -140, 140),
  handSide: hand.side,
  handRotation: clamp(hand.rotation ?? 0, -24, 24),
  perspectiveScale: clamp(0.92 + (hand.y - actor.y) * 0.006, 0.82, 1.14),
  bodyLean: clamp((hand.x - actor.x) * 0.018, -0.16, 0.16)
});
export function getInteractionFrame(kind, frame, progress = 1, actor, target, receiver) {
  if (!kinds.includes(kind)) return null;
  const safe = clamp(Number.isFinite(progress) ? progress : 1, 0, 1);
  const pulse = (Math.sin(frame / 8) + 1) / 2;
  const base = { progress: safe, pulse, opacity: 0.2 + safe * 0.38 + pulse * 0.1, dashOffset: -(frame % 24), contact: safe >= 0.42, handX: undefined, handY: undefined, handLocalX: undefined, handLocalY: undefined, handSide: undefined, handRotation: 0, propX: undefined, propY: undefined, attached: false, released: false, grip: 0, responseIntensity: 0, receiverMotion: null, phase: "approach" };
  if (!actor || !target) return base;
  const direction = target.x < actor.x ? -1 : 1;
  let hand, prop = { x: target.x, y: target.y }, attached = false, released = false, grip = 0, receiverMotion = null;
  if (kind === "reach" || kind === "point" || kind === "assist") {
    hand = handAt(actor, target, safe / 0.52);
  } else if (kind === "hold" && receiver) {
    const giverContact = handAt(actor, target, 1);
    const receiverDirection = actor.x < receiver.x ? -1 : 1;
    const transfer = { x: (giverContact.x + receiver.x + receiverDirection * 7) / 2, y: (giverContact.y + receiver.y - 3) / 2 - 2 };
    const receiverRest = { x: receiver.x + receiverDirection * 7, y: receiver.y - 3, side: receiverDirection, rotation: -8 * receiverDirection };
    const receiverContact = { ...transfer, side: receiverDirection, rotation: 4 * receiverDirection };
    const receiverReach = easeMotion((safe - 0.43) / 0.31);
    const carryT = easeMotion((safe - 0.3) / 0.42);
    const giverCarry = { x: mix(giverContact.x, transfer.x, carryT), y: mix(giverContact.y, transfer.y, carryT) - Math.sin(Math.PI * clamp((safe - 0.3) / 0.42, 0, 1)) * 1.8, side: direction, rotation: mix(giverContact.rotation ?? 0, 5 * direction, carryT) };
    hand = safe < 0.2 ? handAt(actor, target, safe / 0.2) : giverCarry;
    grip = safe < 0.2 ? 0 : safe < 0.3 ? easeMotion((safe - 0.2) / 0.1) : safe < 0.82 ? 1 : 1 - easeMotion((safe - 0.82) / 0.06);
    const receiverHand = { x: mix(receiverRest.x, receiverContact.x, receiverReach), y: mix(receiverRest.y, receiverContact.y, receiverReach) - Math.sin(Math.PI * clamp((safe - 0.43) / 0.31, 0, 1)) * 1.2, side: receiverDirection, rotation: mix(receiverRest.rotation, receiverContact.rotation, receiverReach) };
    const transferred = safe >= 0.84;
    const responseIntensity = easeMotion((safe - 0.64) / 0.2);
    receiverMotion = { handX: receiverHand.x, handY: receiverHand.y, ...localHand(receiver, receiverHand), grip: safe >= 0.78 ? easeMotion((safe - 0.78) / 0.08) : 0, contact: safe >= 0.72, response: responseIntensity > 0.45, responseIntensity, attached: transferred };
    if (!transferred) {
      prop = { x: giverCarry.x, y: giverCarry.y + 1 };
      attached = safe >= 0.2;
    } else {
      const receiverCarry = { x: receiver.x + receiverDirection * 13, y: receiver.y + 5 };
      const carryAway = easeMotion((safe - 0.84) / 0.16);
      const receiverCarryHand = { x: mix(receiverHand.x, receiverCarry.x, carryAway), y: mix(receiverHand.y, receiverCarry.y, carryAway), side: receiverDirection, rotation: mix(receiverHand.rotation, 12 * receiverDirection, carryAway) };
      receiverMotion = { handX: receiverCarryHand.x, handY: receiverCarryHand.y, ...localHand(receiver, receiverCarryHand), grip: 1, contact: true, response: true, responseIntensity: 1, attached: true };
      prop = { x: receiverCarryHand.x, y: receiverCarryHand.y + 1 };
      const releaseGiver = easeMotion((safe - 0.82) / 0.08);
      hand = { ...hand, x: mix(giverCarry.x, transfer.x - direction * 1.5, releaseGiver), y: mix(giverCarry.y, transfer.y - 1, releaseGiver), rotation: mix(giverCarry.rotation, -8 * direction, releaseGiver) };
      attached = true;
    }
  } else {
    const approachEnd = kind === "place" ? 0.36 : 0.4;
    const contactHand = handAt(actor, target, 1);
    const carry = { x: clamp(actor.x + direction * 13, 3, 97), y: clamp(actor.y + 5, 4, 96) };
    if (safe < approachEnd) hand = handAt(actor, target, safe / approachEnd);
    else if (kind === "hold") {
      const carryT = easeMotion((safe - 0.48) / 0.42);
      hand = { x: mix(contactHand.x, carry.x, carryT), y: mix(contactHand.y, carry.y, carryT) - Math.sin(Math.PI * clamp((safe - 0.48) / 0.42, 0, 1)) * 2, side: direction, rotation: mix(contactHand.rotation, 12 * direction, carryT) };
      attached = safe >= 0.44;
      grip = attached ? 1 : easeMotion((safe - 0.4) / 0.04);
      if (attached) prop = { x: hand.x, y: hand.y + 1 };
    } else {
      const liftT = easeMotion((safe - 0.36) / 0.34), lowerT = easeMotion((safe - 0.7) / 0.24);
      const lifted = { x: mix(contactHand.x, carry.x, liftT), y: mix(contactHand.y, carry.y - 5, liftT) - Math.sin(Math.PI * clamp((safe - 0.36) / 0.34, 0, 1)) * 2 };
      const landing = { x: carry.x, y: carry.y + 2 };
      hand = { x: mix(lifted.x, landing.x, lowerT), y: mix(lifted.y, landing.y, lowerT), side: direction, rotation: mix(contactHand.rotation, 2 * direction, lowerT) };
      attached = safe >= 0.42 && safe < 0.94;
      released = safe >= 0.94;
      grip = attached ? 1 : released ? 0 : easeMotion((safe - 0.36) / 0.06);
      if (attached) prop = { x: hand.x, y: hand.y + 1 };
      else if (released) prop = landing;
    }
  }
  const local = localHand(actor, hand);
  const responseIntensity = receiverMotion?.responseIntensity ?? 0;
  return { ...base, handX: hand.x, handY: hand.y, ...local, propX: prop.x, propY: prop.y, attached, released, grip, responseIntensity, receiverMotion, phase: safe < 0.2 ? "approach" : safe < 0.3 ? "grip" : safe < 0.72 ? "transfer" : safe < 0.84 ? "handoff" : "receiver-hold" };
}
export function resolveInteractionTarget(interaction, characters, props) {
  if (!interaction || !Array.isArray(characters) || !Array.isArray(props)) return null;
  const actor = characters.find(item => item.id === interaction.actorId);
  const target = (interaction.targetType === "prop" ? props : characters).find(item => item.id === interaction.targetId);
  const receiver = interaction.handoffToId ? characters.find(item => item.id === interaction.handoffToId) : null;
  if (!actor || !target || (interaction.handoffToId && (!receiver || receiver.id === actor.id))) return null;
  return { actor: { x: actor.x, y: actor.y }, target: { x: target.x, y: target.y }, receiver: receiver ? { x: receiver.x, y: receiver.y } : null };
}


// Select the latest interaction that currently owns or has released a prop.
// Earlier holds must not mask a later handoff/place interaction on the same prop.
export function resolvePropCarrier(interactionFrames, propId) {
  if (!Array.isArray(interactionFrames) || typeof propId !== "string") return null;
  return interactionFrames.filter(entry => entry?.item?.targetType === "prop" && entry.item.targetId === propId && (entry.motion?.attached || entry.motion?.released)).at(-1) ?? null;
}
