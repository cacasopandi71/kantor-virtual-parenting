import { readFile } from "node:fs/promises";

const fail = (message) => {
  console.error(`Invalid Remotion props: ${message}`);
  process.exitCode = 1;
};

export function validateProps(value) {
  const errors = [];
  if (!value || typeof value !== "object" || Array.isArray(value)) return ["root must be an object"];
  const exactKeys = (obj, allowed, path) => {
    for (const key of Object.keys(obj)) if (!allowed.includes(key)) errors.push(`${path} has unknown property '${key}'`);
  };
  exactKeys(value, ["title", "subtitle", "sceneDurationFrames", "scenes"], "root");
  const checkText = (v, name, max) => {
    if (typeof v !== "string" || !v.trim()) errors.push(`${name} must be a non-empty string`);
    else if (v.length > max) errors.push(`${name} exceeds ${max} characters`);
  };
  checkText(value.title, "title", 160);
  checkText(value.subtitle, "subtitle", 260);
  if (!Number.isInteger(value.sceneDurationFrames) || value.sceneDurationFrames < 90 || value.sceneDurationFrames > 180) {
    errors.push("sceneDurationFrames must be an integer from 90 to 180");
  }
  if (!Array.isArray(value.scenes) || value.scenes.length < 1 || value.scenes.length > 6) {
    errors.push("scenes must contain 1 to 6 items");
  } else {
    value.scenes.forEach((scene, index) => {
      const path = `scenes[${index}]`;
      if (!scene || typeof scene !== "object" || Array.isArray(scene)) {
        errors.push(`${path} must be an object`);
        return;
      }
      exactKeys(scene, ["label", "caption", "layout"], path);
      checkText(scene.label, `${path}.label`, 120);
      checkText(scene.caption, `${path}.caption`, 300);
      if (scene.layout !== undefined && !["card", "quote", "checklist"].includes(scene.layout)) {
        errors.push(`${path}.layout must be card, quote, or checklist`);
      }
    });
  }
  return errors;
}

if (process.argv[1] && import.meta.url === new URL(`file://${process.argv[1]}`).href) {
  const input = process.argv[2];
  if (!input) {
    console.error("Usage: node scripts/validate_remotion_props.mjs <props.json>");
    process.exit(2);
  }
  try {
    const props = JSON.parse(await readFile(input, "utf8"));
    const errors = validateProps(props);
    if (errors.length) {
      errors.forEach(fail);
      process.exit(1);
    }
    console.log(`Valid Remotion props: ${input} (${props.scenes.length} scenes × ${props.sceneDurationFrames} frames)`);
  } catch (error) {
    console.error(error.message);
    process.exit(1);
  }
}
