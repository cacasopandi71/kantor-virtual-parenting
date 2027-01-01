import { readFile, writeFile } from "node:fs/promises";
import path from "node:path";

const RULES = [
  { kind: "choose-clothes", terms: ["memilih", "pilih", "dua pilihan", "pakaian", "baju", "sepatu", "buku", "mainan"], label: "Berikan pilihan sederhana", child: "reach", parent: "observe", layout: "split-stage", animation: "gentle-enter" },
  { kind: "practice-dressing", terms: ["mencoba sendiri", "coba sendiri", "mandiri", "berlatih", "latihan", "melakukan sendiri", "belajar sendiri", "kesempatan mencoba"], label: "Beri ruang untuk mencoba", child: "reach", parent: "observe", layout: "center-stage", animation: "float" },
  { kind: "observe-child", terms: ["mengamati", "mengamati anak", "memperhatikan", "menunggu", "awasi dari dekat", "beri waktu", "jangan buru-buru", "tidak mengambil alih"], label: "Dampingi dengan tenang", child: "reach", parent: "observe", layout: "split-stage", animation: "still" },
  { kind: "offer-help", terms: ["membantu", "bantuan", "tolong", "kesulitan", "mendampingi", "arahkan", "mencontohkan"], label: "Bantu seperlunya", child: "help", parent: "help", layout: "focus-card", animation: "gentle-enter" },
  { kind: "celebrate", terms: ["apresiasi", "puji", "pujian", "bangga", "berhasil", "usaha", "rayakan", "terima kasih"], label: "Hargai proses anak", child: "celebrate", parent: "celebrate", layout: "center-stage", animation: "emphasis" },
  { kind: "talk", terms: ["berbicara", "katakan", "jelaskan", "komunikasi", "perasaan", "bertanya", "diskusikan"], label: "Bangun komunikasi positif", child: "sit", parent: "sit", layout: "split-stage", animation: "gentle-enter" }
];
const normalize = (value) => value.toLocaleLowerCase("id-ID").normalize("NFKC").replace(/[“”]/g, '"').replace(/\s+/g, " ").trim();
function splitSentences(script) {
  return script.replace(/\r/g, "").split(/(?<=[.!?])\s+|\n+/).map((s) => s.trim()).filter(Boolean);
}
function chooseRule(sentence) {
  const text = normalize(sentence);
  let best = null;
  for (const rule of RULES) {
    const hits = rule.terms.filter((term) => text.includes(term));
    const score = hits.length ? hits.length * 10 + Math.max(...hits.map((term) => term.length)) / 100 : 0;
    if (!best || score > best.score) best = { rule, score };
  }
  return best && best.score ? best.rule : { kind: "talk", label: "Pahami kebutuhan anak", child: "sit", parent: "sit", layout: "center-stage", animation: "gentle-enter" };
}
function durationFor(sentence) {
  const words = sentence.split(/\s+/).length;
  return Math.max(90, Math.min(450, Math.round((words / 2.35 * 30) / 15) * 15));
}
function sceneFor(sentence, index) {
  const rule = chooseRule(sentence);
  const characters = [{ id: "child-main", role: "child", pose: rule.child, x: rule.layout === "center-stage" ? 43 : 34, y: 61, scale: 0.94, color: "#A8C8D8" }];
  characters.push({ id: "parent-main", role: "parent", pose: rule.parent, x: rule.layout === "center-stage" ? 76 : 73, y: 61, scale: 0.98, color: "#D98252" });
  return {
    id: "scene-" + String(index + 1).padStart(2, "0"),
    durationFrames: durationFor(sentence),
    layout: rule.layout,
    animation: rule.animation,
    characters,
    action: { kind: rule.kind, label: rule.label },
    caption: sentence,
    accent: rule.kind === "celebrate" ? "#6B9A7D" : "#D98252"
  };
}
export function generateStoryboard(script, options = {}) {
  if (typeof script !== "string" || script.trim().length < 20) throw new Error("Naskah harus berupa teks minimal 20 karakter.");
  const sentences = splitSentences(script);
  if (!sentences.length) throw new Error("Naskah tidak memiliki kalimat yang dapat diproses.");
  const scenes = sentences.slice(0, 60).map(sceneFor);
  return {
    storyboard: { version: 1, title: (options.title || sentences[0]).slice(0, 160), format: options.format === "longform" ? "longform" : "shorts", fps: 30, background: "#F7F2E8", scenes },
    report: {
      generator: "albiruni-semantic-storyboard-v0.2",
      sourceSentences: sentences.length,
      generatedScenes: scenes.length,
      truncated: sentences.length > 60,
      sceneDecisions: scenes.map((scene, index) => ({ sceneId: scene.id, sourceSentence: sentences[index], action: scene.action.kind, layout: scene.layout, animation: scene.animation, characterRoles: scene.characters.map((c) => c.role) }))
    }
  };
}
async function main() {
  const args = process.argv.slice(2);
  const input = args[0];
  if (!input) throw new Error("Usage: node scripts/generate_storyboard.mjs <script.txt> [--title '...'] [--format shorts|longform] [--out storyboard.json]");
  const readOption = (name, fallback) => { const i = args.indexOf(name); return i >= 0 ? args[i + 1] : fallback; };
  const script = await readFile(input, "utf8");
  const result = generateStoryboard(script, { title: readOption("--title", ""), format: readOption("--format", "shorts") });
  const output = readOption("--out", "remotion/engine/generated-storyboard.json");
  await writeFile(output, JSON.stringify(result.storyboard, null, 2) + "\n");
  const reportPath = output + ".report.json";
  await writeFile(reportPath, JSON.stringify(result.report, null, 2) + "\n");
  console.log("Generated " + result.storyboard.scenes.length + " semantic scenes -> " + output);
  console.log("Decision report -> " + reportPath);
}
if (process.argv[1] && import.meta.url === new URL("file://" + path.resolve(process.argv[1])).href) {
  main().catch((error) => { console.error(error.message); process.exit(1); });
}
