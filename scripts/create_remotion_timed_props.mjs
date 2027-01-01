import { readFile, writeFile } from "node:fs/promises";
import { spawnSync } from "node:child_process";
import path from "node:path";

export const FPS = 30;
export const PAUSE_SECONDS = 0.35;
export function cleanNarration(text) {
  return String(text ?? "").replace(/[{}\\]/g, "").replace(/[\r\n]/g, " ");
}
export function safeLocalAsset(name, extensions) {
  return typeof name === "string" && /^[A-Za-z0-9][A-Za-z0-9._-]*$/.test(name) && extensions.some(ext => name.toLowerCase().endsWith(ext));
}
export function makeCues(text, audioSeconds) {
  const words = cleanNarration(text).trim().split(/\s+/).filter(Boolean);
  if (!words.length || !Number.isFinite(audioSeconds) || audioSeconds <= 0) throw new Error("Narration text and positive audio duration are required");
  const chunks = [];
  for (let i = 0; i < words.length; i += 4) chunks.push(words.slice(i, i + 4).join(" "));
  const totalWeight = chunks.reduce((sum, chunk) => sum + chunk.length, 0);
  let elapsedWeight = 0;
  return chunks.map((chunk, index) => {
    const startFrame = Math.floor((elapsedWeight / totalWeight) * audioSeconds * FPS);
    elapsedWeight += chunk.length;
    const endFrame = index === chunks.length - 1
      ? Math.ceil(audioSeconds * FPS)
      : Math.floor((elapsedWeight / totalWeight) * audioSeconds * FPS);
    return { text: chunk, startFrame, durationFrames: Math.max(1, endFrame - startFrame) };
  });
}
export function validateTimedCues(cues, narrationFrames) {
  if (!Array.isArray(cues) || cues.length < 1) throw new Error("Timed cues must be a non-empty array");
  let previousStart = -1;
  return cues.map((cue, index) => {
    if (!cue || typeof cue.text !== "string" || !cue.text.trim()
      || !Number.isInteger(cue.startFrame) || !Number.isInteger(cue.durationFrames)
      || cue.startFrame < 0 || cue.durationFrames < 1
      || cue.startFrame < previousStart
      || cue.startFrame + cue.durationFrames > narrationFrames) {
      throw new Error(`Invalid or out-of-range timed cue at index ${index}`);
    }
    previousStart = cue.startFrame;
    return { text: cue.text.trim(), startFrame: cue.startFrame, durationFrames: cue.durationFrames };
  });
}
export function buildTimedProps(manifest, durationByScene) {
  if (!Array.isArray(manifest.scenes) || manifest.scenes.length < 1 || manifest.scenes.length > 6) throw new Error("scenes must contain 1 to 6 items");
  const musicVolume = manifest.musicVolume ?? 0.12;
  if (!Number.isFinite(musicVolume) || musicVolume < 0 || musicVolume > 0.2) throw new Error("musicVolume must be between 0 and 0.2");
  const scenes = manifest.scenes.map((scene, index) => {
    if (!scene || !safeLocalAsset(scene.footage, [".mp4"]) || !safeLocalAsset(scene.narration, [".wav", ".mp3", ".m4a"])) throw new Error(`Scene ${index} must use safe local footage and narration filenames`);
    const audioSeconds = durationByScene[index];
    if (!Number.isFinite(audioSeconds) || audioSeconds <= 0) throw new Error(`Invalid narration duration for scene ${index}`);
    const narrationFrames = Math.ceil(audioSeconds * FPS);
    const cues = scene.cues === undefined
      ? makeCues(scene.narrationText, audioSeconds)
      : validateTimedCues(scene.cues, narrationFrames);
    return {
      ...scene,
      narrationFrames,
      durationFrames: Math.ceil((audioSeconds + PAUSE_SECONDS) * FPS),
      cues
    };
  });
  if (!safeLocalAsset(manifest.music, [".wav", ".mp3", ".m4a"])) throw new Error("music must be a safe local audio filename");
  return { title: manifest.title, music: manifest.music, musicVolume, scenes };
}
function probeDuration(file) {
  const result = spawnSync("ffprobe", ["-v","error","-show_entries","format=duration","-of","default=noprint_wrappers=1:nokey=1",file], { encoding:"utf8" });
  if (result.status !== 0) throw new Error(`ffprobe failed for ${file}: ${result.stderr}`);
  const seconds = Number(result.stdout.trim());
  if (!Number.isFinite(seconds) || seconds <= 0) throw new Error(`Invalid duration for ${file}`);
  return seconds;
}
if (process.argv[1] && import.meta.url === new URL(`file://${path.resolve(process.argv[1])}`).href) {
  const [input, output] = process.argv.slice(2);
  if (!input || !output) { console.error("Usage: node scripts/create_remotion_timed_props.mjs <manifest.json> <output.json>"); process.exit(2); }
  try {
    const manifest = JSON.parse(await readFile(input, "utf8"));
    if (!Array.isArray(manifest.scenes) || manifest.scenes.length < 1 || manifest.scenes.length > 6) throw new Error("scenes must contain 1 to 6 items");
    if (!safeLocalAsset(manifest.music, [".wav", ".mp3", ".m4a"])) throw new Error("music must be a safe local audio filename");
    for (const [index, scene] of manifest.scenes.entries()) {
      if (!scene || !safeLocalAsset(scene.footage, [".mp4"]) || !safeLocalAsset(scene.narration, [".wav", ".mp3", ".m4a"])) throw new Error(`Scene ${index} must use safe local footage and narration filenames`);
      if (scene.cues !== undefined) validateTimedCues(scene.cues, Number.MAX_SAFE_INTEGER);
    }
    const durations = manifest.scenes.map(scene => probeDuration(path.resolve("public/remotion-test", scene.narration)));
    const props = buildTimedProps(manifest, durations);
    const total = props.scenes.reduce((sum, scene) => sum + scene.durationFrames, 0);
    if (total > 180 * FPS) throw new Error("total duration exceeds 180 seconds");
    await writeFile(output, JSON.stringify(props, null, 2) + "\n");
    console.log(`Generated timed props: ${props.scenes.length} scenes, ${total} frames (${(total/FPS).toFixed(2)}s)`);
  } catch (error) { console.error(error.message); process.exit(1); }
}
