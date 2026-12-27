import test from "node:test";
import assert from "node:assert/strict";
import { buildTimedProps, makeCues } from "./create_remotion_timed_props.mjs";

test("matches 30fps rounding and the production 0.35-second pause", () => {
  const props = buildTimedProps({ title:"test", music:"music.wav", scenes:[{footage:"f.mp4",narration:"n.wav",narrationText:"Satu dua tiga empat lima"}] }, [3]);
  assert.equal(props.scenes[0].narrationFrames, 90);
  assert.equal(props.scenes[0].durationFrames, 101);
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
