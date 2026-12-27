import { readFile, mkdir } from "node:fs/promises";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { validateProps } from "./validate_remotion_props.mjs";

const [inputArg, outputArg] = process.argv.slice(2);
if (!inputArg || !outputArg) {
  console.error("Usage: npm run remotion:render -- <props.json> <output.mp4>");
  process.exit(2);
}

const input = path.resolve(inputArg);
const output = path.resolve(outputArg);
if (path.extname(input).toLowerCase() !== ".json") {
  console.error("Input must be a .json props file");
  process.exit(2);
}
if (path.extname(output).toLowerCase() !== ".mp4") {
  console.error("Output must use the .mp4 extension");
  process.exit(2);
}
if (input === output) {
  console.error("Input and output paths must be different");
  process.exit(2);
}

let props;
try {
  props = JSON.parse(await readFile(input, "utf8"));
} catch (error) {
  console.error(`Cannot read props JSON: ${error.message}`);
  process.exit(1);
}

const errors = validateProps(props);
if (errors.length) {
  errors.forEach((error) => console.error(`Invalid Remotion props: ${error}`));
  process.exit(1);
}

await mkdir(path.dirname(output), { recursive: true });
const npx = process.platform === "win32" ? "npx.cmd" : "npx";
const args = [
  "remotion", "render", "remotion/index.ts", "ParentingShort", output,
  `--props=${input}`, "--codec=h264", "--crf=23", "--pixel-format=yuv420p",
  "--license-key=free-license"
];
console.log(`Rendering ${props.scenes.length} scenes × ${props.sceneDurationFrames} frames to ${output}`);
const result = spawnSync(npx, args, { stdio: "inherit", shell: process.platform === "win32" });
if (result.error) {
  console.error(result.error.message);
  process.exit(1);
}
process.exit(result.status ?? 1);
