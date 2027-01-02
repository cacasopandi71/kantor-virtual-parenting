import test from "node:test";
import assert from "node:assert/strict";
import { ATMOSPHERE_PRESETS, getAtmosphereFrame } from "../remotion/engine/atmosphere_profiles.mjs";

test("declares six supported atmosphere presets",()=>{
 assert.deepEqual([...ATMOSPHERE_PRESETS],["neutral","warm","calm","playful","focused","supportive"]);
});
test("atmosphere frame is deterministic and bounded",()=>{
 const a=getAtmosphereFrame("warm",42,0.7);
 assert.deepEqual(a,getAtmosphereFrame("warm",42,0.7));
 assert.ok(a.opacity>=0 && a.opacity<=1);
 assert.ok(a.backgroundImage.includes("radial-gradient"));
});
test("zero intensity disables atmosphere and full intensity remains bounded",()=>{
 assert.equal(getAtmosphereFrame("calm",12,0).opacity,0);
 assert.ok(getAtmosphereFrame("playful",12,1).opacity<=0.84);
});
test("unknown presets and non-finite inputs safely fall back",()=>{
 assert.deepEqual(getAtmosphereFrame("unknown",Number.NaN,Number.NaN),getAtmosphereFrame("neutral",0,0.5));
});
