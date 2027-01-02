import test from "node:test";
import assert from "node:assert/strict";
import { generateStoryboard } from "./generate_storyboard.mjs";
import { validateStoryboard } from "./validate_storyboard.mjs";
import { getEmotionVisualProfile } from "../remotion/engine/emotion_profiles.mjs";
test("maps child independence and parent observation to matching visual choices", () => {
  const { storyboard } = generateStoryboard("Anak perlu kesempatan mencoba sendiri. Orang tua mengamati dengan tenang dan memberi waktu.");
  assert.equal(storyboard.scenes[0].action.kind, "practice-dressing");
  assert.equal(storyboard.scenes[0].characters.find((c) => c.role === "parent").pose, "observe");
  assert.equal(storyboard.scenes[1].action.kind, "observe-child");
  assert.equal(storyboard.scenes[1].animation, "still");
});
test("selects help and celebration scenes from meaning cues", () => {
  const { storyboard } = generateStoryboard("Saat anak kesulitan, tawarkan bantuan. Apresiasi setiap usaha dan rayakan proses belajarnya.");
  assert.equal(storyboard.scenes[0].action.kind, "offer-help");
  assert.equal(storyboard.scenes[0].layout, "focus-card");
  assert.equal(storyboard.scenes[1].action.kind, "celebrate");
  assert.equal(storyboard.scenes[1].animation, "emphasis");
});
test("generates a schema-compatible storyboard and decision report", () => {
  const result = generateStoryboard("Ajak anak memilih dua pakaian yang nyaman. Biarkan anak mencoba sendiri tanpa terburu-buru.", { title: "Belajar Mandiri" });
  assert.deepEqual(validateStoryboard(result.storyboard), []);
  assert.equal(result.report.generatedScenes, 2);
  assert.equal(result.report.sceneDecisions[0].action, "choose-clothes");
});
test("supports longform and caps scene count", () => {
  const script = Array.from({ length: 62 }, (_, i) => "Bagian " + (i + 1) + " mengajak orang tua memahami kebutuhan anak.").join(" ");
  const result = generateStoryboard(script, { format: "longform" });
  assert.equal(result.storyboard.format, "longform");
  assert.equal(result.storyboard.scenes.length, 60);
  assert.equal(result.report.truncated, true);
});
test("rejects empty or too-short scripts", () => assert.throws(() => generateStoryboard("Pendek."), /minimal 20 karakter/));

test("recognizes context, emotion, and causal links across sentences", () => {
  const { report } = generateStoryboard("Saat belajar membaca, anak merasa frustrasi karena huruf terasa sulit. Akibatnya, ia mulai menangis dan menolak melanjutkan.");
  assert.equal(report.sceneDecisions[0].context, "learning");
  assert.equal(report.sceneDecisions[0].emotion, "frustrated");
  assert.equal(report.sceneDecisions[0].causality.relation, "cause");
  assert.equal(report.sceneDecisions[1].context, "emotion-regulation");
  assert.equal(report.sceneDecisions[1].emotion, "sad");
  assert.equal(report.sceneDecisions[1].causality.relation, "effect");
  assert.equal(report.sceneDecisions[1].causality.linksToPrevious, true);
});
test("extracts multi-step parenting strategies and adapts parent pose", () => {
  const { storyboard, report } = generateStoryboard("Akui perasaan anak terlebih dahulu. Beri dua pilihan sederhana, lalu beri waktu agar ia mencoba sendiri. Setelah itu, hargai usaha dan puji prosesnya.");
  assert.ok(report.sceneDecisions[0].parentingStrategies.includes("validate-emotion"));
  assert.equal(storyboard.scenes[0].action.kind, "offer-help");
  assert.ok(report.sceneDecisions[1].parentingStrategies.includes("offer-limited-choice"));
  assert.equal(storyboard.scenes[1].action.kind, "choose-clothes");
  assert.ok(report.sceneDecisions[2].parentingStrategies.includes("encourage-autonomy"));
  assert.equal(storyboard.scenes[2].characters.find((c) => c.role === "parent").pose, "observe");
  assert.ok(report.sceneDecisions[3].parentingStrategies.includes("praise-effort"));
  assert.equal(storyboard.scenes[3].action.kind, "celebrate");
});
test("detects contrast and sequence cues without inventing a causal relation", () => {
  const { report } = generateStoryboard("Anak ingin mencoba sendiri. Namun, ia meminta bantuan saat kesulitan. Setelah itu, orang tua memberi contoh singkat.");
  assert.equal(report.sceneDecisions[1].causality.relation, "contrast");
  assert.equal(report.sceneDecisions[1].causality.linksToPrevious, true);
  assert.equal(report.sceneDecisions[2].causality.relation, "sequence");
  assert.equal(report.sceneDecisions[2].causality.linksToPrevious, true);
});

test("carries detected emotion into each scene for visual rendering", () => {
  const { storyboard } = generateStoryboard("Anak merasa sedih dan kecewa. Ia penasaran untuk mencoba lagi.");
  assert.equal(storyboard.scenes[0].emotion, "sad");
  assert.equal(storyboard.scenes[1].emotion, "curious");
  assert.deepEqual(getEmotionVisualProfile("sad"), { expression: "drooping-eyes", bodyLanguage: "slumped-posture", motion: "gentle-sway" });
  assert.equal(getEmotionVisualProfile("unknown").expression, "neutral");
});
test("keeps legacy storyboard scenes without emotion valid", () => {
  const { storyboard } = generateStoryboard("Orang tua mendampingi anak belajar dengan sabar.");
  delete storyboard.scenes[0].emotion;
  assert.deepEqual(validateStoryboard(storyboard), []);
});
