import { mkdir } from "node:fs/promises";
import { spawnSync } from "node:child_process";
import path from "node:path";

const dir = path.resolve("public/remotion-test");
await mkdir(dir, { recursive: true });
const run = (args) => {
  const result = spawnSync("ffmpeg", ["-y", "-hide_banner", "-loglevel", "error", ...args], { stdio: "inherit" });
  if (result.error) throw result.error;
  if (result.status !== 0) throw new Error(`ffmpeg exited with ${result.status}`);
};
const duration = "3";
const colors = ["#315B86", "#8A5638", "#3E705B", "#76558A"];
for (let i = 0; i < colors.length; i++) {
  run(["-f", "lavfi", "-i", `color=c=${colors[i]}:s=540x960:r=30:d=${duration}`, "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", path.join(dir, `footage-${i}.mp4`)]);
  run(["-f", "lavfi", "-i", `sine=frequency=${440 + i * 110}:sample_rate=44100:duration=${duration}`, "-ac", "2", "-c:a", "pcm_s16le", path.join(dir, `narration-${i}.wav`)]);
}
run(["-f", "lavfi", "-i", `sine=frequency=110:sample_rate=44100:duration=6`, "-af", "volume=0.15", "-ac", "2", "-c:a", "pcm_s16le", path.join(dir, "music.wav")]);
console.log(`Generated isolated synthetic media assets in ${dir}`);
