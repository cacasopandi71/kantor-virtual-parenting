import test from "node:test";
import assert from "node:assert/strict";
import { generateStoryboard } from "./generate_storyboard.mjs";
import { validateStoryboard } from "./validate_storyboard.mjs";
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
