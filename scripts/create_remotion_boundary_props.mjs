import { writeFile } from "node:fs/promises";

const scene = (index) => ({
  label: `ADEGAN ${String(index + 1).padStart(2, "0")}`,
  caption: "Konten sintetis untuk pengujian batas durasi."
});

const cases = [
  { name: "min", sceneDurationFrames: 90, scenes: [scene(0)] },
  { name: "max", sceneDurationFrames: 180, scenes: Array.from({ length: 6 }, (_, i) => scene(i)) }
];

for (const testCase of cases) {
  const props = {
    title: "Uji Batas Durasi Remotion",
    subtitle: "Pengujian teknis sintetis, bukan konten produksi.",
    sceneDurationFrames: testCase.sceneDurationFrames,
    scenes: testCase.scenes
  };
  await writeFile(`out/remotion-${testCase.name}-props.json`, JSON.stringify(props, null, 2) + "\n");
  console.log(`Created ${testCase.name} boundary props: ${props.scenes.length} scenes × ${props.sceneDurationFrames} frames`);
}
