import { readFile } from "node:fs/promises";
import path from "node:path";

const enums = {
  layout: ["center-stage", "split-stage", "focus-card"],
  animation: ["gentle-enter", "float", "emphasis", "still"],
  transition: ["cut", "fade", "slide-left", "slide-right", "zoom"],
  camera: ["static", "push-in", "pull-out", "pan-left", "pan-right"],
  focus: ["balanced", "action", "child", "parent", "teacher"],
  atmosphere: ["neutral", "warm", "calm", "playful", "focused", "supportive"],
  depth: ["background", "midground", "foreground"],
  role: ["child", "parent", "teacher"],
  pose: ["neutral", "reach", "observe", "help", "celebrate", "sit"],
  action: ["choose-clothes", "practice-dressing", "observe-child", "offer-help", "celebrate", "talk"],
  emotion: ["neutral", "frustrated", "sad", "anxious", "proud", "curious", "calm", "tense"],
  prop: ["shirt", "pants", "hanger", "clothing-rack", "basket", "book", "toy"],
  interaction: ["reach", "hold", "point", "assist", "place"],
  targetType: ["prop", "character"]
};
const color = /^#[0-9a-f]{6}$/i;
const isObject = value => value !== null && typeof value === "object" && !Array.isArray(value);
const checkKeys = (value, allowed, pathName, errors) => {
  if (isObject(value)) for (const key of Object.keys(value)) if (!allowed.includes(key)) errors.push(`${pathName} contains unsupported property "${key}"`);
};
const checkEnum = (value, values, pathName, errors) => {
  if (!values.includes(value)) errors.push(`${pathName} is unsupported`);
};

export function validateStoryboard(data) {
  const errors = [];
  if (!isObject(data)) return ["storyboard must be an object"];
  checkKeys(data, ["version", "title", "format", "fps", "background", "scenes"], "storyboard", errors);
  if (data.version !== 1) errors.push("version must equal 1");
  if (typeof data.title !== "string" || !data.title.trim() || data.title.length > 160) errors.push("title must be non-empty and at most 160 characters");
  if (!["shorts", "longform"].includes(data.format)) errors.push("format must be shorts or longform");
  if (data.fps !== 30) errors.push("fps must equal 30");
  if (data.background !== undefined && (typeof data.background !== "string" || !color.test(data.background))) errors.push("background must be a hex color");
  if (!Array.isArray(data.scenes) || data.scenes.length < 1 || data.scenes.length > 60) return [...errors, "scenes must contain 1 to 60 entries"];

  const ids = new Set();
  data.scenes.forEach((scene, index) => {
    const p = `scenes[${index}]`;
    if (!isObject(scene)) { errors.push(`${p} must be an object`); return; }
    checkKeys(scene, ["id", "durationFrames", "layout", "animation", "transition", "camera", "emotion", "characters", "props", "interactions", "action", "caption", "accent", "focus", "atmosphere"], p, errors);
    if (typeof scene.id !== "string" || !/^[a-z0-9][a-z0-9-]{1,47}$/.test(scene.id)) errors.push(`${p}.id is invalid`);
    else if (ids.has(scene.id)) errors.push(`${p}.id must be unique`);
    else ids.add(scene.id);
    if (!Number.isInteger(scene.durationFrames) || scene.durationFrames < 45 || scene.durationFrames > 1800) errors.push(`${p}.durationFrames must be an integer from 45 to 1800`);
    checkEnum(scene.layout, enums.layout, `${p}.layout`, errors);
    checkEnum(scene.animation, enums.animation, `${p}.animation`, errors);
    if (scene.emotion !== undefined) checkEnum(scene.emotion, enums.emotion, `${p}.emotion`, errors);

    if (scene.transition !== undefined) {
      const t = scene.transition;
      if (!isObject(t)) errors.push(`${p}.transition must be an object`);
      else {
        checkKeys(t, ["type", "durationFrames"], `${p}.transition`, errors);
        checkEnum(t.type, enums.transition, `${p}.transition.type`, errors);
        if (!Number.isInteger(t.durationFrames) || t.durationFrames < 1 || t.durationFrames > 30) errors.push(`${p}.transition.durationFrames must be an integer from 1 to 30`);
        if (Number.isInteger(scene.durationFrames) && Number.isInteger(t.durationFrames) && t.durationFrames >= scene.durationFrames) errors.push(`${p}.transition.durationFrames must be shorter than the scene`);
      }
    }
    if (scene.camera !== undefined) {
      const c = scene.camera;
      if (!isObject(c)) errors.push(`${p}.camera must be an object`);
      else {
        checkKeys(c, ["type", "intensity"], `${p}.camera`, errors);
        checkEnum(c.type, enums.camera, `${p}.camera.type`, errors);
        if (c.intensity !== undefined && (!Number.isFinite(c.intensity) || c.intensity < 0 || c.intensity > 1)) errors.push(`${p}.camera.intensity must be between 0 and 1`);
      }
    }
    if (scene.focus !== undefined) {
      const f = scene.focus;
      if (!isObject(f)) errors.push(`${p}.focus must be an object`);
      else {
        checkKeys(f, ["target", "intensity"], `${p}.focus`, errors);
        checkEnum(f.target, enums.focus, `${p}.focus.target`, errors);
        if (f.intensity !== undefined && (!Number.isFinite(f.intensity) || f.intensity < 0 || f.intensity > 1)) errors.push(`${p}.focus.intensity must be between 0 and 1`);
      }
    }
    if (scene.atmosphere !== undefined) {
      const a = scene.atmosphere;
      if (!isObject(a)) errors.push(`${p}.atmosphere must be an object`);
      else {
        checkKeys(a, ["preset", "intensity"], `${p}.atmosphere`, errors);
        checkEnum(a.preset, enums.atmosphere, `${p}.atmosphere.preset`, errors);
        if (a.intensity !== undefined && (!Number.isFinite(a.intensity) || a.intensity < 0 || a.intensity > 1)) errors.push(`${p}.atmosphere.intensity must be between 0 and 1`);
      }
    }
    if (!Array.isArray(scene.characters) || scene.characters.length < 1 || scene.characters.length > 4) errors.push(`${p}.characters must contain 1 to 4 characters`);
    else scene.characters.forEach((character, j) => {
      const q = `${p}.characters[${j}]`;
      if (!isObject(character)) { errors.push(`${q} must be an object`); return; }
      checkKeys(character, ["id", "role", "pose", "x", "y", "scale", "color", "depth"], q, errors);
      if (typeof character.id !== "string" || !character.id.trim()) errors.push(`${q}.id is required`);
      checkEnum(character.role, enums.role, `${q}.role`, errors);
      checkEnum(character.pose, enums.pose, `${q}.pose`, errors);
      if (![character.x, character.y].every(v => Number.isFinite(v) && v >= 0 && v <= 100)) errors.push(`${q}.x and y must be between 0 and 100`);
      if (!Number.isFinite(character.scale) || character.scale < 0.35 || character.scale > 1.8) errors.push(`${q}.scale must be between 0.35 and 1.8`);
      if (typeof character.color !== "string" || !color.test(character.color)) errors.push(`${q}.color must be a hex color`);
      if (character.depth !== undefined) checkEnum(character.depth, enums.depth, `${q}.depth`, errors);
    });
    const propIds = new Set();
    if (scene.props !== undefined) {
      if (!Array.isArray(scene.props) || scene.props.length < 1 || scene.props.length > 12) errors.push(`${p}.props must contain 1 to 12 props`);
      else scene.props.forEach((prop, j) => {
        const q = `${p}.props[${j}]`;
        if (!isObject(prop)) { errors.push(`${q} must be an object`); return; }
        checkKeys(prop, ["id", "kind", "x", "y", "scale", "color", "depth"], q, errors);
        if (typeof prop.id !== "string" || !/^[a-z0-9][a-z0-9-]{1,47}$/.test(prop.id)) errors.push(`${q}.id is invalid`);
        else if (propIds.has(prop.id)) errors.push(`${q}.id must be unique`); else propIds.add(prop.id);
        checkEnum(prop.kind, enums.prop, `${q}.kind`, errors);
        if (![prop.x, prop.y].every(v => Number.isFinite(v) && v >= 0 && v <= 100)) errors.push(`${q}.x and y must be between 0 and 100`);
        if (!Number.isFinite(prop.scale) || prop.scale < 0.35 || prop.scale > 1.8) errors.push(`${q}.scale must be between 0.35 and 1.8`);
        if (typeof prop.color !== "string" || !color.test(prop.color)) errors.push(`${q}.color must be a hex color`);
        if (prop.depth !== undefined) checkEnum(prop.depth, enums.depth, `${q}.depth`, errors);
      });
    }
    if (scene.interactions !== undefined) {
      if (!Array.isArray(scene.interactions) || scene.interactions.length < 1 || scene.interactions.length > 12) errors.push(`${p}.interactions must contain 1 to 12 interactions`);
      else {
        const interactionIds = new Set();
        const characterIds = new Set(Array.isArray(scene.characters) ? scene.characters.filter(isObject).map(character => character.id) : []);
        scene.interactions.forEach((interaction, j) => {
          const q = `${p}.interactions[${j}]`;
          if (!isObject(interaction)) { errors.push(`${q} must be an object`); return; }
          checkKeys(interaction, ["id", "kind", "actorId", "targetType", "targetId", "progress", "handoffToId"], q, errors);
          if (typeof interaction.id !== "string" || !/^[a-z0-9][a-z0-9-]{1,47}$/.test(interaction.id)) errors.push(`${q}.id is invalid`);
          else if (interactionIds.has(interaction.id)) errors.push(`${q}.id must be unique`); else interactionIds.add(interaction.id);
          checkEnum(interaction.kind, enums.interaction, `${q}.kind`, errors);
          if (!characterIds.has(interaction.actorId)) errors.push(`${q}.actorId must reference a scene character`);
          checkEnum(interaction.targetType, enums.targetType, `${q}.targetType`, errors);
          if (interaction.targetType === "prop" && !propIds.has(interaction.targetId)) errors.push(`${q}.targetId must reference a scene prop`);
          if (interaction.targetType === "character" && !characterIds.has(interaction.targetId)) errors.push(`${q}.targetId must reference a scene character`);
          if (interaction.targetType === "character" && interaction.actorId === interaction.targetId) errors.push(`${q} cannot target its own actor`);
          if (interaction.progress !== undefined && (!Number.isFinite(interaction.progress) || interaction.progress < 0 || interaction.progress > 1)) errors.push(`${q}.progress must be between 0 and 1`);
          if (interaction.handoffToId !== undefined && (!characterIds.has(interaction.handoffToId) || interaction.handoffToId === interaction.actorId || interaction.targetType !== "prop" || interaction.kind !== "hold")) errors.push(`${q}.handoffToId must reference another scene character on a prop hold interaction`);
        });
      }
    }
    if (!isObject(scene.action)) errors.push(`${p}.action is invalid`);
    else {
      checkKeys(scene.action, ["kind", "label"], `${p}.action`, errors);
      checkEnum(scene.action.kind, enums.action, `${p}.action.kind`, errors);
      if (typeof scene.action.label !== "string" || !scene.action.label.trim() || scene.action.label.length > 100) errors.push(`${p}.action.label is invalid`);
    }
    if (typeof scene.caption !== "string" || !scene.caption.trim() || scene.caption.length > 300) errors.push(`${p}.caption is invalid`);
    if (scene.accent !== undefined && (typeof scene.accent !== "string" || !color.test(scene.accent))) errors.push(`${p}.accent must be a hex color`);
  });
  return errors;
}

if (process.argv[1] && import.meta.url === new URL(`file://${path.resolve(process.argv[1])}`).href) {
  const file = process.argv[2];
  if (!file) { console.error("Usage: node scripts/validate_storyboard.mjs <storyboard.json>"); process.exit(2); }
  try {
    const data = JSON.parse(await readFile(file, "utf8"));
    const errors = validateStoryboard(data);
    if (errors.length) { errors.forEach(error => console.error(error)); process.exit(1); }
    console.log(`Valid storyboard: ${data.scenes.length} scenes, ${data.format}, ${data.scenes.reduce((n, scene) => n + scene.durationFrames, 0)} frames`);
  } catch (error) { console.error(error.message); process.exit(1); }
}
