import { spawnSync } from "node:child_process";
import { access, mkdir } from "node:fs/promises";
import path from "node:path";

export const LOUDNORM_FILTER = "loudnorm=I=-16:TP=-1.5:LRA=11";

export function buildArgs(input, output) {
  if (typeof input !== "string" || !input.trim() || typeof output !== "string" || !output.trim()) {
    throw new Error("Usage: node scripts/normalize_remotion_audio.mjs <input.mp4> <output.mp4>");
  }
  if (path.resolve(input) === path.resolve(output)) {
    throw new Error("Input and output must be different files");
  }
  if (path.extname(input).toLowerCase() !== ".mp4" || path.extname(output).toLowerCase() !== ".mp4") {
    throw new Error("Input and output must use .mp4 files");
  }
  return [
    "-y", "-hide_banner", "-i", input,
    "-map", "0:v:0", "-map", "0:a:0",
    "-c:v", "copy", "-af", LOUDNORM_FILTER,
    "-c:a", "aac", "-b:a", "128k", "-ar", "48000",
    "-movflags", "+faststart", output
  ];
}

export function normalize(input, output) {
  const args = buildArgs(input, output);
  const result = spawnSync("ffmpeg", args, { encoding: "utf8", timeout: 120000, maxBuffer: 4 * 1024 * 1024 });
  if (result.error) throw result.error;
  if (result.status !== 0) throw new Error(`FFmpeg loudness normalization failed: ${(result.stderr || "").slice(-6000)}`);
  return { input, output, filter: LOUDNORM_FILTER };
}

if (process.argv[1] && import.meta.url === new URL(`file://${path.resolve(process.argv[1])}`).href) {
  const [input, output] = process.argv.slice(2);
  try {
    if (!input || !output) throw new Error("Usage: node scripts/normalize_remotion_audio.mjs <input.mp4> <output.mp4>");
    await mkdir(path.dirname(path.resolve(output)), { recursive: true });
    await access(input);
    const result = normalize(input, output);
    await access(output);
    console.log(JSON.stringify(result));
  } catch (error) {
    console.error(error.message);
    process.exit(1);
  }
}
