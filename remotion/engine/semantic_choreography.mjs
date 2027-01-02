const palette = { shirt: "#A8C8D8", pants: "#D6B48C", rack: "#B48A67", basket: "#D7B77A", book: "#8BAE91", toy: "#E8B36F" };
const positions = {
  "choose-clothes": [{ id: "auto-shirt", kind: "shirt", x: 56, y: 54, scale: 0.76, color: palette.shirt, depth: "foreground" }, { id: "auto-rack", kind: "clothing-rack", x: 82, y: 55, scale: 0.72, color: palette.rack, depth: "midground" }],
  "practice-dressing": [{ id: "auto-shirt", kind: "shirt", x: 55, y: 51, scale: 0.7, color: palette.shirt, depth: "foreground" }, { id: "auto-pants", kind: "pants", x: 69, y: 54, scale: 0.68, color: palette.pants, depth: "foreground" }, { id: "auto-basket", kind: "basket", x: 83, y: 68, scale: 0.66, color: palette.basket, depth: "midground" }],
  "observe-child": [{ id: "auto-toy", kind: "toy", x: 55, y: 58, scale: 0.68, color: palette.toy, depth: "foreground" }, { id: "auto-book", kind: "book", x: 72, y: 63, scale: 0.62, color: palette.book, depth: "midground" }],
  "offer-help": [{ id: "auto-shirt", kind: "shirt", x: 55, y: 54, scale: 0.72, color: palette.shirt, depth: "foreground" }, { id: "auto-basket", kind: "basket", x: 80, y: 66, scale: 0.62, color: palette.basket, depth: "midground" }],
  celebrate: [{ id: "auto-toy", kind: "toy", x: 56, y: 53, scale: 0.72, color: palette.toy, depth: "foreground" }],
  talk: [{ id: "auto-book", kind: "book", x: 55, y: 56, scale: 0.72, color: palette.book, depth: "foreground" }]
};
const interactionPlans = {
  "choose-clothes": [{ kind: "reach", actor: "child", target: "auto-shirt" }],
  "practice-dressing": [{ kind: "reach", actor: "child", target: "auto-shirt" }, { kind: "hold", actor: "child", target: "auto-pants" }, { kind: "place", actor: "child", target: "auto-basket" }],
  "observe-child": [{ kind: "reach", actor: "child", target: "auto-toy" }, { kind: "point", actor: "parent", target: "child" }],
  "offer-help": [{ kind: "assist", actor: "parent", target: "child" }, { kind: "hold", actor: "child", target: "auto-shirt" }],
  celebrate: [{ kind: "hold", actor: "child", target: "auto-toy" }, { kind: "point", actor: "parent", target: "child" }],
  talk: [{ kind: "point", actor: "parent", target: "auto-book" }, { kind: "reach", actor: "child", target: "auto-book" }]
};
const slug = value => String(value ?? "scene").toLowerCase().replace(/[^a-z0-9-]+/g, "-").replace(/^-|-$/g, "").slice(0, 32) || "scene";

export function resolveSceneChoreography(scene) {
  if (!scene || !scene.action || !Array.isArray(scene.characters)) return { props: scene?.props ?? [], interactions: scene?.interactions ?? [], source: "explicit-or-empty" };
  const action = scene.action.kind;
  const child = scene.characters.find(character => character.role === "child") ?? scene.characters[0];
  const parent = scene.characters.find(character => character.role === "parent") ?? scene.characters.find(character => character.id !== child.id);
  const generatedProps = positions[action] ?? positions.talk;
  const props = scene.props ?? generatedProps;
  const propIds = new Set(props.map(prop => prop.id));
  const actorByRole = { child: child, parent: parent ?? child };
  const planned = (interactionPlans[action] ?? interactionPlans.talk).map(item => { const template = (positions[action] ?? positions.talk).find(prop => prop.id === item.target); const matching = template ? props.find(prop => prop.kind === template.kind) : null; return { ...item, resolvedTarget: item.target === "child" ? "child" : (matching?.id ?? props[0]?.id) }; }).filter(item => actorByRole[item.actor] && (item.resolvedTarget === "child" ? child && actorByRole[item.actor].id !== child.id : propIds.has(item.resolvedTarget)));
  const interactions = scene.interactions ?? planned.map((item, index) => ({
    id: `auto-${slug(scene.id)}-${index + 1}`,
    kind: item.kind,
    actorId: actorByRole[item.actor].id,
    targetType: item.target === "child" ? "character" : "prop",
    targetId: item.resolvedTarget === "child" ? child.id : item.resolvedTarget,
    progress: 1
  }));
  return { props, interactions, source: scene.props || scene.interactions ? "mixed-explicit" : "semantic-auto" };
}

export function getChoreographyProgress(frame, index, total, durationFrames, maxProgress = 1) {
  if (!Number.isFinite(frame) || !Number.isFinite(index) || !Number.isFinite(total) || !Number.isFinite(durationFrames) || total < 1 || durationFrames < 1) return 0;
  const slot = durationFrames / total;
  const start = index * slot + slot * 0.12;
  const active = Math.max(1, slot * 0.76);
  const t = Math.max(0, Math.min(1, (frame - start) / active));
  const eased = t * t * (3 - 2 * t);
  return Math.max(0, Math.min(1, maxProgress)) * eased;
}
