import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { validateStoryboard } from "./validate_storyboard.mjs";
const sample=JSON.parse(await readFile(new URL("../remotion/engine/sample-storyboard.json",import.meta.url),"utf8"));
test("accepts parenting sample storyboard",()=>assert.deepEqual(validateStoryboard(sample),[]));
test("rejects duplicate scene identifiers",()=>{const d=structuredClone(sample);d.scenes[1].id=d.scenes[0].id;assert.ok(validateStoryboard(d).some(e=>e.includes("must be unique")));});
test("rejects unsafe character positions, roles, and colors",()=>{const d=structuredClone(sample);d.scenes[0].characters[0].x=140;d.scenes[0].characters[0].role="unknown";d.scenes[0].characters[0].color="red";const e=validateStoryboard(d);assert.ok(e.some(x=>x.includes("x and y")));assert.ok(e.some(x=>x.includes("role")));assert.ok(e.some(x=>x.includes("color")));});
test("rejects invalid durations and animations",()=>{const d=structuredClone(sample);d.scenes[0].durationFrames=2;d.scenes[0].animation="spin";const e=validateStoryboard(d);assert.ok(e.some(x=>x.includes("durationFrames")));assert.ok(e.some(x=>x.includes("animation")));});
test("rejects empty scene collections",()=>assert.ok(validateStoryboard({...sample,scenes:[]}).some(e=>e.includes("1 to 60"))));
test("accepts optional supported transition settings",()=>{const d=structuredClone(sample);d.scenes[1].transition={type:"fade",durationFrames:18};assert.deepEqual(validateStoryboard(d),[]);});
test("rejects invalid transition type, duration, and extra keys",()=>{const d=structuredClone(sample);d.scenes[0].transition={type:"flash",durationFrames:90,unexpected:true};const e=validateStoryboard(d);assert.ok(e.some(x=>x.includes("transition.type")));assert.ok(e.some(x=>x.includes("transition.durationFrames")));assert.ok(e.some(x=>x.includes("unsupported property")));});
test("rejects transition duration equal to or longer than its scene",()=>{const d=structuredClone(sample);d.scenes[0].transition={type:"fade",durationFrames:d.scenes[0].durationFrames};assert.ok(validateStoryboard(d).some(x=>x.includes("shorter than the scene")));});
test("accepts a supported camera move and bounded intensity",()=>{const d=structuredClone(sample);d.scenes[0].camera={type:"push-in",intensity:0.7};assert.deepEqual(validateStoryboard(d),[]);});
test("rejects unknown camera moves, invalid intensity, and extra keys",()=>{const d=structuredClone(sample);d.scenes[0].camera={type:"orbit",intensity:1.5,unexpected:true};const e=validateStoryboard(d);assert.ok(e.some(x=>x.includes("camera.type")));assert.ok(e.some(x=>x.includes("camera.intensity")));assert.ok(e.some(x=>x.includes("camera contains unsupported property")));});

test("accepts optional visual focus and character depth",()=>{const d=structuredClone(sample);d.scenes[0].focus={target:"child",intensity:0.7};d.scenes[0].characters[0].depth="foreground";assert.deepEqual(validateStoryboard(d),[]);});
test("rejects unsupported focus target, intensity, and character depth",()=>{const d=structuredClone(sample);d.scenes[0].focus={target:"camera",intensity:2,unexpected:true};d.scenes[0].characters[0].depth="near";const e=validateStoryboard(d);assert.ok(e.some(x=>x.includes("focus.target")));assert.ok(e.some(x=>x.includes("focus.intensity")));assert.ok(e.some(x=>x.includes("focus contains unsupported")));assert.ok(e.some(x=>x.includes("depth is unsupported")));});

test("accepts optional atmosphere preset and intensity",()=>{const d=structuredClone(sample);d.scenes[0].atmosphere={preset:"supportive",intensity:0.45};assert.deepEqual(validateStoryboard(d),[]);});
test("rejects unsupported atmosphere preset, intensity, and extra keys",()=>{const d=structuredClone(sample);d.scenes[0].atmosphere={preset:"storm",intensity:1.5,unexpected:true};const e=validateStoryboard(d);assert.ok(e.some(x=>x.includes("atmosphere.preset")));assert.ok(e.some(x=>x.includes("atmosphere.intensity")));assert.ok(e.some(x=>x.includes("atmosphere contains unsupported")));});

test("rejects unknown properties at every schema object boundary", () => {
  const cases = [
    d => { d.unexpected = true; },
    d => { d.scenes[0].unexpected = true; },
    d => { d.scenes[0].characters[0].unexpected = true; },
    d => { d.scenes[0].action.unexpected = true; },
    d => { d.scenes[0].camera = { type: "static", unexpected: true }; },
    d => { d.scenes[0].focus.unexpected = true; },
    d => { d.scenes[0].atmosphere.unexpected = true; },
    d => { d.scenes[0].transition.unexpected = true; },
    d => { d.scenes[0].props[0].unexpected = true; },
    d => { d.scenes[0].interactions[0].unexpected = true; }
  ];
  for (const mutate of cases) {
    const d = structuredClone(sample);
    mutate(d);
    assert.ok(validateStoryboard(d).some(error => error.includes("unsupported property")), JSON.stringify(d));
  }
});
test("rejects unsupported emotion enum values", () => {
  const d = structuredClone(sample);
  d.scenes[0].emotion = "excited";
  assert.ok(validateStoryboard(d).some(error => error.includes("emotion is unsupported")));
});
test("rejects malformed optional nested objects instead of throwing", () => {
  for (const key of ["transition", "camera", "focus", "atmosphere"]) {
    const d = structuredClone(sample);
    d.scenes[0][key] = null;
    assert.ok(validateStoryboard(d).some(error => error.includes(key)));
  }
});

test("accepts semantic props and actor-to-prop interactions",()=>{const d=structuredClone(sample);d.scenes[0].props=[{id:"shirt-choice",kind:"shirt",x:58,y:55,scale:0.8,color:"#A8C8D8",depth:"foreground"}];d.scenes[0].interactions=[{id:"child-reaches-shirt",kind:"reach",actorId:"child-main",targetType:"prop",targetId:"shirt-choice",progress:0.75}];assert.deepEqual(validateStoryboard(d),[]);});
test("rejects duplicate, malformed props and invalid interaction references",()=>{const d=structuredClone(sample);d.scenes[0].props=[{id:"shirt-choice",kind:"shirt",x:58,y:55,scale:0.8,color:"#A8C8D8"},{id:"shirt-choice",kind:"dragon",x:140,y:55,scale:0.1,color:"blue"}];d.scenes[0].interactions=[{id:"bad-link",kind:"teleport",actorId:"unknown",targetType:"prop",targetId:"missing",progress:2}];const e=validateStoryboard(d);for(const f of ["props[1].id must be unique","props[1].kind","props[1].x and y","props[1].scale","props[1].color","interaction","actorId","targetId","progress"])assert.ok(e.some(x=>x.includes(f)),f);});
test("accepts optional handoff recipient in storyboard v1 and rejects invalid recipients",()=>{const d=structuredClone(sample);d.scenes[0].interactions[1].handoffToId="parent-main";assert.deepEqual(validateStoryboard(d),[]);const bad=structuredClone(d);bad.scenes[0].interactions[1].handoffToId="missing-character";assert.ok(validateStoryboard(bad).some(e=>e.includes("handoffToId")));const wrongKind=structuredClone(d);wrongKind.scenes[0].interactions[0].handoffToId="parent-main";assert.ok(validateStoryboard(wrongKind).some(e=>e.includes("handoffToId")));});
test("rejects malformed prop and interaction objects and self-targeting",()=>{const d=structuredClone(sample);d.scenes[0].props=[null];d.scenes[0].interactions=[{id:"self-target",kind:"assist",actorId:"child-main",targetType:"character",targetId:"child-main",unexpected:true}];const e=validateStoryboard(d);assert.ok(e.some(x=>x.includes("props[0] must be an object")));assert.ok(e.some(x=>x.includes("cannot target its own actor")));assert.ok(e.some(x=>x.includes("unsupported property")));});

test("JSON Schema exposes the same optional P0.9 contracts as the runtime validator", async () => {
  const schema=JSON.parse(await readFile(new URL("../remotion/engine/storyboard.schema.json",import.meta.url),"utf8"));
  const scene=schema.properties.scenes.items;
  assert.equal(scene.additionalProperties,false);
  assert.ok(scene.properties.props.items.additionalProperties===false);
  assert.deepEqual(scene.properties.props.items.properties.kind.enum,["shirt","pants","hanger","clothing-rack","basket","book","toy"]);
  assert.ok(scene.properties.interactions.items.additionalProperties===false);
  assert.deepEqual(scene.properties.interactions.items.properties.kind.enum,["reach","hold","point","assist","place"]);
  assert.deepEqual(scene.properties.interactions.items.properties.targetType.enum,["prop","character"]);
});
