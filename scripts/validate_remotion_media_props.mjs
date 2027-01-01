import { readFile } from "node:fs/promises";

const safeAsset = (value) =>
  typeof value === "string" &&
  value.length <= 120 &&
  /^[a-zA-Z0-9][a-zA-Z0-9._-]*\.(mp4|wav|mp3|m4a)$/i.test(value);

export function validateMediaProps(value) {
  const errors = [];
  if (!value || typeof value !== "object" || Array.isArray(value)) return ["root must be an object"];
  const exact = (obj, allowed, path) => {
    for (const key of Object.keys(obj)) if (!allowed.includes(key)) errors.push(`${path} has unknown property '${key}'`);
  };
  const text = (v, path, max) => {
    if (typeof v !== "string" || !v.trim()) errors.push(`${path} must be non-empty`);
    else if (v.length > max) errors.push(`${path} exceeds ${max} characters`);
  };
  exact(value, ["title", "sceneDurationFrames", "music", "scenes"], "root");
  text(value.title, "title", 160);
  if (!Number.isInteger(value.sceneDurationFrames) || value.sceneDurationFrames < 30 || value.sceneDurationFrames > 180) {
    errors.push("sceneDurationFrames must be an integer from 30 to 180");
  }
  if (!safeAsset(value.music) || !/\.(wav|mp3|m4a)$/i.test(value.music || "")) errors.push("music must be a safe local audio filename");
  if (!Array.isArray(value.scenes) || value.scenes.length < 1 || value.scenes.length > 6) {
    errors.push("scenes must contain 1 to 6 items");
  } else {
    value.scenes.forEach((scene, i) => {
      const p = `scenes[${i}]`;
      if (!scene || typeof scene !== "object" || Array.isArray(scene)) { errors.push(`${p} must be an object`); return; }
      exact(scene, ["footage", "narration", "label", "caption"], p);
      if (!safeAsset(scene.footage) || !/\.mp4$/i.test(scene.footage || "")) errors.push(`${p}.footage must be a safe local MP4 filename`);
      if (!safeAsset(scene.narration) || !/\.(wav|mp3|m4a)$/i.test(scene.narration || "")) errors.push(`${p}.narration must be a safe local audio filename`);
      text(scene.label, `${p}.label`, 120);
      text(scene.caption, `${p}.caption`, 300);
    });
  }
  return errors;
}

if (process.argv[1] && import.meta.url === new URL(`file://${process.argv[1]}`).href) {
  const input = process.argv[2];
  if (!input) { console.error("Usage: node scripts/validate_remotion_media_props.mjs <props.json>"); process.exit(2); }
  try {
    const props = JSON.parse(await readFile(input, "utf8"));
    const errors = validateMediaProps(props);
    if (errors.length) { errors.forEach(e => console.error(`Invalid media props: ${e}`)); process.exit(1); }
    console.log(`Valid local media contract: ${props.scenes.length} scenes`);
  } catch (error) { console.error(error.message); process.exit(1); }
}
