import test from "node:test";
import assert from "node:assert/strict";
import { buildTimedProps, makeCues, cleanNarration } from "./create_remotion_timed_props.mjs";

test("matches 30fps rounding and the production 0.35-second pause", () => {
  const props = buildTimedProps({ title:"test", music:"music.wav", scenes:[{footage:"f.mp4",narration:"n.wav",narrationText:"Satu dua tiga empat lima"}] }, [3]);
  assert.equal(props.scenes[0].narrationFrames, 90);
  assert.equal(props.scenes[0].durationFrames, 101);
});
test("preserves semantic visual metadata without changing media or timing contract", () => {
  const props = buildTimedProps({title:"uji",music:"music.wav",scenes:[{footage:"f.mp4",narration:"n.wav",narrationText:"Pilih pakaian",visualKind:"choose-clothes",label:"Pilih pakaian"}]},[2]);
  assert.equal(props.scenes[0].visualKind,"choose-clothes");
  assert.equal(props.scenes[0].footage,"f.mp4");
  assert.equal(props.scenes[0].narration,"n.wav");
  assert.equal(props.scenes[0].narrationFrames,60);
  assert.equal(props.scenes[0].durationFrames,71);
});
test("splits subtitles into groups of four and allocates proportional frames", () => {
  const cues = makeCues("satu dua tiga empat lima enam", 2);
  assert.deepEqual(cues.map(x => x.text), ["satu dua tiga empat", "lima enam"]);
  assert.equal(cues[0].startFrame, 0);
  assert.equal(cues.at(-1).startFrame + cues.at(-1).durationFrames, 60);
});
test("rejects empty narration and music volume above the guarded ceiling", () => {
  assert.throws(() => makeCues("  ", 2));
  assert.throws(() => buildTimedProps({title:"x",music:"m.wav",musicVolume:0.5,scenes:[{narrationText:"test"}]}, [1]), /musicVolume/);
});
test("rejects missing or excessive scene collections", () => {
  assert.throws(() => buildTimedProps({scenes:[]}, []), /1 to 6/);
  assert.throws(() => buildTimedProps({scenes:Array(7).fill({narrationText:"test"})}, Array(7).fill(1)), /1 to 6/);
});

test("sanitizes ASS control characters and line breaks like the FFmpeg editor", () => {
  assert.equal(cleanNarration("A{{B} C\\D\nE"), "AB CD E");
  assert.deepEqual(makeCues("A{tag} B\\ C\nD E", 2).map(x => x.text), ["Atag B C D", "E"]);
});
test("rejects unsafe media filenames before probing or rendering", () => {
  const manifest = {title:"x",music:"music.wav",scenes:[{footage:"../evil.mp4",narration:"n.wav",narrationText:"uji"}]};
  assert.throws(() => buildTimedProps(manifest, [1]), /safe local/);
});
