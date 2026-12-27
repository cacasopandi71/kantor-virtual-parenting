import { writeFile } from "node:fs/promises";

const scene = (index) => ({
  label: `ADEGAN ${String(index + 1).padStart(2, "0")}`,
  caption: "Konten sintetis untuk pengujian batas durasi."
});

const cases = [
  { name: "min", sceneDurationFrames: 90, scenes: [scene(0)] },
  { name: "max", sceneDurationFrames: 180, scenes: Array.from({ length: 6 }, (_, i) => scene(i)) },
  {
    name: "long-copy",
    sceneDurationFrames: 120,
    title: "Membangun Kemandirian Anak Melalui Kebiasaan Kecil yang Dilakukan Secara Konsisten Setiap Hari",
    subtitle: "Orang tua dapat mendampingi dengan sabar, memberi ruang untuk mencoba, dan menghargai setiap proses belajar anak sesuai tahap perkembangannya.",
    scenes: [
      { label: "BERI KESEMPATAN ANAK UNTUK MENCOBA SENDIRI", caption: "Mulailah dari aktivitas sederhana yang aman, lalu biarkan anak berlatih tanpa terburu-buru mengambil alih." },
      { label: "DAMPINGI DENGAN SABAR DAN PENUH PERHATIAN", caption: "Berikan petunjuk singkat ketika diperlukan dan sesuaikan bantuan dengan kebutuhan anak pada saat itu." },
      { label: "APRESIASI PROSES DAN USAHA ANAK", caption: "Sampaikan penghargaan yang tulus terhadap usaha anak, termasuk ketika hasilnya belum sempurna." }
    ]
  }
];

for (const testCase of cases) {
  const props = {
    title: testCase.title ?? "Uji Batas Durasi Remotion",
    subtitle: testCase.subtitle ?? "Pengujian teknis sintetis, bukan konten produksi.",
    sceneDurationFrames: testCase.sceneDurationFrames,
    scenes: testCase.scenes
  };
  await writeFile(`out/remotion-${testCase.name}-props.json`, JSON.stringify(props, null, 2) + "\n");
  console.log(`Created ${testCase.name} test props: ${props.scenes.length} scenes × ${props.sceneDurationFrames} frames`);
}