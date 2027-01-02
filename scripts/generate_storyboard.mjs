import { readFile, writeFile } from "node:fs/promises";
import path from "node:path";

const RULES = [
  { kind: "choose-clothes", terms: ["memilih", "pilih", "dua pilihan", "pakaian", "baju", "sepatu", "buku", "mainan"], label: "Berikan pilihan sederhana", child: "reach", parent: "observe", layout: "split-stage", animation: "gentle-enter" },
  { kind: "practice-dressing", terms: ["mencoba sendiri", "coba sendiri", "mandiri", "berlatih", "latihan", "melakukan sendiri", "belajar sendiri", "kesempatan mencoba"], label: "Beri ruang untuk mencoba", child: "reach", parent: "observe", layout: "center-stage", animation: "float" },
  { kind: "observe-child", terms: ["mengamati", "mengamati anak", "memperhatikan", "menunggu", "awasi dari dekat", "beri waktu", "jangan buru-buru", "tidak mengambil alih"], label: "Dampingi dengan tenang", child: "reach", parent: "observe", layout: "split-stage", animation: "still" },
  { kind: "offer-help", terms: ["membantu", "bantuan", "tolong", "kesulitan", "mendampingi", "arahkan", "mencontohkan", "langkah demi langkah"], label: "Bantu seperlunya", child: "help", parent: "help", layout: "focus-card", animation: "gentle-enter" },
  { kind: "celebrate", terms: ["apresiasi", "puji", "pujian", "bangga", "berhasil", "usaha", "rayakan", "terima kasih"], label: "Hargai proses anak", child: "celebrate", parent: "celebrate", layout: "center-stage", animation: "emphasis" },
  { kind: "talk", terms: ["berbicara", "katakan", "jelaskan", "komunikasi", "perasaan", "bertanya", "diskusikan"], label: "Bangun komunikasi positif", child: "sit", parent: "sit", layout: "split-stage", animation: "gentle-enter" }
];
const CONTEXTS = [
  ["self-care", ["berpakaian", "baju", "sepatu", "mandi", "sikat gigi", "makan sendiri", "toilet"]],
  ["learning", ["belajar", "membaca", "menulis", "mengerjakan", "latihan", "tugas"]],
  ["play", ["bermain", "mainan", "balok", "menggambar", "berkreasi"]],
  ["transition", ["beralih", "berganti", "bersiap", "sebelum tidur", "pulang", "berangkat", "rutinitas"]],
  ["emotion-regulation", ["marah", "menangis", "kecewa", "frustrasi", "kesal", "takut", "cemas"]],
  ["social", ["berbagi", "bergiliran", "teman", "bertengkar", "konflik"]]
];
const EMOTIONS = [
  ["frustrated", ["frustrasi", "kesal", "marah", "jengkel", "sulit sekali"]],
  ["sad", ["sedih", "menangis", "kecewa", "kehilangan"]],
  ["anxious", ["takut", "cemas", "khawatir", "ragu"]],
  ["proud", ["bangga", "berhasil", "senang", "gembira", "apresiasi"]],
  ["curious", ["penasaran", "ingin tahu", "bertanya", "mencoba"]],
  ["calm", ["tenang", "sabar", "nyaman", "perlahan"]]
];
const STRATEGIES = [
  ["validate-emotion", ["akui perasaan", "validasi", "pahami perasaan", "wajar merasa", "dengarkan perasaan"]],
  ["offer-limited-choice", ["beri pilihan", "dua pilihan", "pilih sendiri", "pilihan sederhana"]],
  ["wait-and-observe", ["beri waktu", "tunggu", "mengamati", "jangan buru-buru", "tidak mengambil alih"]],
  ["scaffold-stepwise", ["langkah demi langkah", "contohkan", "bantu bagian", "arahkan", "tunjukkan caranya"]],
  ["encourage-autonomy", ["mencoba sendiri", "mandiri", "kesempatan mencoba", "biarkan anak"]],
  ["praise-effort", ["hargai usaha", "apresiasi", "puji usaha", "fokus pada proses"]],
  ["set-gentle-boundary", ["batasan", "aturan", "tidak boleh", "dengan tegas dan tenang"]],
  ["co-regulate", ["tarik napas", "tenangkan diri", "temani sampai tenang", "atur napas"]]
];
const normalize = (value) => value.toLocaleLowerCase("id-ID").normalize("NFKC").replace(/[“”]/g, '"').replace(/\s+/g, " ").trim();
function splitSentences(script) {
  // Promote explicit sequencing connectors into scene boundaries so a
  // multi-step parenting instruction becomes separate, reviewable scenes.
  const expanded = script
    .replace(/,\s+(lalu|kemudian|setelah itu|selanjutnya)\s+/gi, ". $1 ")
    .replace(/\r/g, "");
  return expanded.split(/(?<=[.!?])\s+|\n+/).map((s) => s.trim()).filter(Boolean);
}
function matchesAny(text, terms) { return terms.some((term) => text.includes(term)); }
function classifyContext(sentence) {
  const text = normalize(sentence);
  const found = CONTEXTS.find(([, terms]) => matchesAny(text, terms));
  return found ? found[0] : "general-parenting";
}
function classifyEmotion(sentence) {
  const text = normalize(sentence);
  const found = EMOTIONS.find(([, terms]) => matchesAny(text, terms));
  if (found) return found[0];
  if (matchesAny(text, ["jangan", "hindari", "berhenti", "tidak mau"])) return "tense";
  return "neutral";
}
function detectCausality(sentence, previousSentence = "") {
  const text = normalize(sentence);
  const previous = normalize(previousSentence);
  const cause = matchesAny(text, ["karena", "sebab", "disebabkan", "ketika"]) || /\bsebab\b/.test(text);
  const effect = matchesAny(text, ["sehingga", "akibatnya", "maka", "oleh karena itu", "agar", "supaya"]);
  const contrast = matchesAny(text, ["namun", "tetapi", "meskipun", "walaupun"]);
  const continuation = matchesAny(text, ["kemudian", "setelah itu", "selanjutnya", "lalu"]);
  const relation = cause ? "cause" : effect ? "effect" : contrast ? "contrast" : continuation ? "sequence" : "standalone";
  return { relation, linksToPrevious: Boolean(previous) && (cause || effect || contrast || continuation), cue: [cause, effect, contrast, continuation].some(Boolean) ? (text.match(/\b(karena|sehingga|akibatnya|maka|namun|tetapi|meskipun|walaupun|kemudian|setelah itu|selanjutnya|lalu)\b/) || [])[0] || null : null };
}
function extractStrategies(sentence) {
  const text = normalize(sentence);
  return STRATEGIES.filter(([, terms]) => matchesAny(text, terms)).map(([id]) => id);
}
function chooseRule(sentence, context, emotion, strategies) {
  const text = normalize(sentence);
  let best = null;
  for (const rule of RULES) {
    const hits = rule.terms.filter((term) => text.includes(term));
    const score = hits.length ? hits.length * 10 + Math.max(...hits.map((term) => term.length)) / 100 : 0;
    if (!best || score > best.score) best = { rule, score };
  }
  // Prefer a concrete action phrase, but let an explicit parenting strategy
  // refine a generic "talk" match such as validating a child's feelings.
  if (strategies.includes("offer-limited-choice")) return RULES[0];
  if (best && best.score && best.rule.kind !== "talk") return best.rule;
  if (strategies.includes("wait-and-observe") || strategies.includes("encourage-autonomy")) return RULES[2];
  if (strategies.includes("scaffold-stepwise") || strategies.includes("validate-emotion") || strategies.includes("co-regulate") || strategies.includes("set-gentle-boundary")) return RULES[3];
  if (strategies.includes("praise-effort")) return RULES[4];
  if (context === "emotion-regulation" || emotion === "frustrated" || emotion === "sad" || emotion === "anxious") return RULES[5];
  return { kind: "talk", label: "Pahami kebutuhan anak", child: "sit", parent: "sit", layout: "center-stage", animation: "gentle-enter" };
}
function durationFor(sentence) {
  const words = sentence.split(/\s+/).length;
  return Math.max(90, Math.min(450, Math.round((words / 2.35 * 30) / 15) * 15));
}
function sceneFor(sentence, index, previousSentence = "") {
  const context = classifyContext(sentence);
  const emotion = classifyEmotion(sentence);
  const causality = detectCausality(sentence, previousSentence);
  const strategies = extractStrategies(sentence);
  const rule = chooseRule(sentence, context, emotion, strategies);
  const parentPose = strategies.includes("wait-and-observe") || strategies.includes("encourage-autonomy") ? "observe" : rule.parent;
  const characters = [{ id: "child-main", role: "child", pose: rule.child, x: rule.layout === "center-stage" ? 43 : 34, y: 61, scale: 0.94, color: "#A8C8D8" }];
  characters.push({ id: "parent-main", role: "parent", pose: parentPose, x: rule.layout === "center-stage" ? 76 : 73, y: 61, scale: 0.98, color: "#D98252" });
  return {
    id: "scene-" + String(index + 1).padStart(2, "0"),
    durationFrames: durationFor(sentence),
    layout: rule.layout,
    animation: emotion === "proud" ? "emphasis" : emotion === "tense" ? "still" : rule.animation,
    emotion,
    characters,
    action: { kind: rule.kind, label: rule.label },
    caption: sentence,
    accent: emotion === "proud" ? "#6B9A7D" : emotion === "anxious" || emotion === "sad" ? "#6B819A" : "#D98252"
  };
}
export function generateStoryboard(script, options = {}) {
  if (typeof script !== "string" || script.trim().length < 20) throw new Error("Naskah harus berupa teks minimal 20 karakter.");
  const sentences = splitSentences(script);
  if (!sentences.length) throw new Error("Naskah tidak memiliki kalimat yang dapat diproses.");
  const scenes = sentences.slice(0, 60).map((sentence, index, list) => sceneFor(sentence, index, index > 0 ? list[index - 1] : ""));
  return {
    storyboard: { version: 1, title: (options.title || sentences[0]).slice(0, 160), format: options.format === "longform" ? "longform" : "shorts", fps: 30, background: "#F7F2E8", scenes },
    report: {
      generator: "albiruni-semantic-storyboard-v0.2",
      sourceSentences: sentences.length,
      generatedScenes: scenes.length,
      truncated: sentences.length > 60,
      sceneDecisions: scenes.map((scene, index) => {
        const sentence = sentences[index];
        const previousSentence = index > 0 ? sentences[index - 1] : "";
        return {
          sceneId: scene.id,
          sourceSentence: sentence,
          action: scene.action.kind,
          layout: scene.layout,
          animation: scene.animation,
          characterRoles: scene.characters.map((c) => c.role),
          context: classifyContext(sentence),
          emotion: classifyEmotion(sentence),
          causality: detectCausality(sentence, previousSentence),
          parentingStrategies: extractStrategies(sentence)
        };
      })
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
