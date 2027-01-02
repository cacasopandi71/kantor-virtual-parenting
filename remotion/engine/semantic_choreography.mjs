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
const normalize = value => String(value ?? "").toLocaleLowerCase("id-ID").normalize("NFKC").replace(/[“”]/g, '"').replace(/[^\\p{L}\\p{N}' -]+/gu, " ").replace(/\\s+/g, " ").trim();
const has = (text, patterns) => patterns.some(pattern => pattern.test(text));
const NEGATORS = ["jangan", "tidak", "tak", "bukan", "belum", "tanpa", "hindari", "berhenti", "don't", "do not", "not", "never", "avoid"];
function isNegated(text, pattern) {
  const match = pattern.exec(text);
  if (!match) return false;
  const prefix = text.slice(Math.max(text.lastIndexOf(".", match.index), text.lastIndexOf(",", match.index), text.lastIndexOf(";", match.index), 0), match.index);
  const words = prefix.trim().split(/\\s+/).slice(-4);
  return words.some(word => NEGATORS.includes(word));
}
function classifyContext(text) {
  if (has(text, [/\\b(baju|pakaian|berpakaian|celana|sepatu|kaus kaki|kancing|resleting)\\b/])) return "self-care";
  if (has(text, [/\\b(belajar|membaca|menulis|mengerjakan|latihan|tugas|huruf|angka)\\b/])) return "learning";
  if (has(text, [/\\b(bermain|mainan|balok|menggambar|berkreasi)\\b/])) return "play";
  if (has(text, [/\\b(marah|menangis|kecewa|frustrasi|kesal|takut|cemas|sedih)\\b/])) return "emotion-regulation";
  if (has(text, [/\\b(berbagi|bergiliran|teman|bertengkar|konflik)\\b/])) return "social";
  if (has(text, [/\\b(beralih|berganti|bersiap|rutinitas|sebelum tidur|pulang|berangkat)\\b/])) return "transition";
  return "general-parenting";
}
function classifyRelations(text, previousText) {
  const cue = text.match(/\\b(karena|sebab|sehingga|akibatnya|maka|oleh karena itu|namun|tetapi|meskipun|walaupun|kemudian|setelah itu|selanjutnya|lalu|jika|apabila|ketika|saat)\\b/)?.[0] ?? null;
  const relation = /\\b(karena|sebab|disebabkan)\\b/.test(text) ? "cause"
    : /\\b(sehingga|akibatnya|maka|oleh karena itu)\\b/.test(text) ? "effect"
    : /\\b(namun|tetapi|meskipun|walaupun)\\b/.test(text) ? "contrast"
    : /\\b(kemudian|setelah itu|selanjutnya|lalu)\\b/.test(text) ? "sequence"
    : /\\b(jika|apabila|ketika|saat)\\b/.test(text) ? "condition" : "standalone";
  return { relation, cue, linksToPrevious: Boolean(previousText) && ["effect", "contrast", "sequence"].includes(relation) };
}
function inferSemanticAction(text, fallbackAction, relation) {
  const observeCue = /\\b(mengamati|memperhatikan|menunggu|beri waktu|memberi waktu|jangan buru buru|tidak mengambil alih|jangan mengambil alih|biarkan anak|beri kesempatan)\\b/;
  const helpCue = /\\b(membantu|bantuan|bantu|menolong|pertolongan|mendampingi|mencontohkan|arahkan)\\b/;
  const practiceCue = /\\b(mencoba sendiri|coba sendiri|biarkan anak mencoba|biarkan ia mencoba|berlatih|latihan|mandiri|melakukan sendiri|belajar sendiri|kesempatan mencoba)\\b/;
  const choiceCue = /\\b(memilih|pilih|dua pilihan|pilihan sederhana)\\b/;
  const praiseCue = /\\b(apresiasi|puji|pujian|bangga|berhasil|hargai usaha|rayakan)\\b/;
  const negatedTakeover = /\\b(mengambil alih|langsung membantu|terburu buru membantu)\\b/;
  const negatedHelp = isNegated(text, helpCue);
  const positiveHelp = helpCue.test(text) && !negatedHelp;
  if (observeCue.test(text) || isNegated(text, negatedTakeover) || (negatedHelp && /\\b(waktu|sendiri|mencoba|menunggu)\\b/.test(text))) return "observe-child";
  if (practiceCue.test(text) && !isNegated(text, practiceCue)) return "practice-dressing";
  if (choiceCue.test(text) && !isNegated(text, choiceCue)) return "choose-clothes";
  if (positiveHelp && (relation === "condition" || /\\b(kesulitan|meminta|membutuhkan|perlu bantuan)\\b/.test(text))) return "offer-help";
  if (relation === "effect" && /\\b(menangis|sedih|kecewa|frustrasi|kesal|cemas|takut)\\b/.test(text) && !negatedHelp) return "offer-help";
  if (praiseCue.test(text) && !isNegated(text, praiseCue)) return "celebrate";
  if (positiveHelp) return "offer-help";
  return fallbackAction && positions[fallbackAction] ? fallbackAction : "talk";
}
function propsForContext(action, context, text) {
  if (context === "self-care" && has(text, [/\\b(baju|pakaian|berpakaian|celana|kancing|resleting)\\b/])) return positions[action === "choose-clothes" ? action : "practice-dressing"];
  if (context === "learning") return [{ id: "auto-book", kind: "book", x: 58, y: 57, scale: 0.72, color: palette.book, depth: "foreground" }];
  if (context === "play") return [{ id: "auto-toy", kind: "toy", x: 58, y: 57, scale: 0.72, color: palette.toy, depth: "foreground" }];
  return positions[action] ?? positions.talk;
}
function targetForProp(item, props, templateProps) {
  if (item.target === "child") return "child";
  const template = templateProps.find(prop => prop.id === item.target);
  return props.find(prop => prop.kind === template?.kind)?.id ?? props[0]?.id;
}

export function resolveSceneChoreography(scene, context = {}) {
  if (!scene || !scene.action || !Array.isArray(scene.characters)) return { props: scene?.props ?? [], interactions: scene?.interactions ?? [], source: "explicit-or-empty", semantic: null };
  const text = normalize([scene.action.label, scene.caption].filter(Boolean).join(". "));
  const previousText = normalize(context.previousCaption ?? "");
  const relation = classifyRelations(text, previousText);
  const topic = classifyContext(text);
  const action = inferSemanticAction(text, scene.action.kind, relation.relation);
  const observeParent = /\\b(mengamati|menunggu|tidak mengambil alih|jangan mengambil alih|beri waktu|memberi waktu|biarkan anak)\\b/.test(text) || isNegated(text, /\\b(membantu|mengambil alih)\\b/);
  const child = scene.characters.find(character => character.role === "child") ?? scene.characters[0];
  const parent = scene.characters.find(character => character.role === "parent") ?? scene.characters.find(character => character.id !== child.id);
  const templateProps = positions[action] ?? positions.talk;
  const generatedProps = propsForContext(action, topic, text);
  const props = scene.props ?? generatedProps;
  const propIds = new Set(props.map(prop => prop.id));
  const actorByRole = { child, parent: parent ?? child };
  const basePlan = interactionPlans[action] ?? interactionPlans.talk;
  const semanticPlan = basePlan.map(item => ({ ...item, resolvedTarget: targetForProp(item, props, templateProps) }));
  if (observeParent && !semanticPlan.some(item => item.actor === "parent" && item.target === "child")) semanticPlan.push({ kind: "point", actor: "parent", target: "child", resolvedTarget: "child" });
  const planned = semanticPlan.filter(item => actorByRole[item.actor] && (item.resolvedTarget === "child" ? child && actorByRole[item.actor].id !== child.id : propIds.has(item.resolvedTarget)));
  const interactions = scene.interactions ?? planned.map((item, index) => ({
    id: `auto-${slug(scene.id)}-${index + 1}`,
    kind: item.kind,
    actorId: actorByRole[item.actor].id,
    targetType: item.resolvedTarget === "child" ? "character" : "prop",
    targetId: item.resolvedTarget === "child" ? child.id : item.resolvedTarget,
    progress: 1
  }));
  return { props, interactions, source: scene.props || scene.interactions ? "mixed-explicit" : "semantic-auto", semantic: { action, context: topic, relation, observeParent, negationDetected: NEGATORS.some(word => text.includes(word)) } };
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
