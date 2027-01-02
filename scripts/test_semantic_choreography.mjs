import test from "node:test";
import assert from "node:assert/strict";
import { resolveSceneChoreography, getChoreographyProgress } from "../remotion/engine/semantic_choreography.mjs";
const chars=[{id:"kid",role:"child",x:40,y:60},{id:"mom",role:"parent",x:75,y:60}];
const scene=kind=>({id:"sample-scene",action:{kind},characters:structuredClone(chars)});
test("maps each parenting action to relevant props and actor-target gestures",()=>{
 const cases={"choose-clothes":"shirt","practice-dressing":"pants","observe-child":"toy","offer-help":"shirt",celebrate:"toy",talk:"book"};
 for(const [action,kind] of Object.entries(cases)){const plan=resolveSceneChoreography(scene(action));assert.ok(plan.props.some(prop=>prop.kind===kind),action);assert.ok(plan.interactions.length>=1,action);assert.ok(plan.interactions.every(item=>item.actorId&&item.targetId),action);}
});
test("creates ordered multi-step dressing and supportive-help choreography",()=>{
 const dressing=resolveSceneChoreography(scene("practice-dressing"));assert.deepEqual(dressing.interactions.map(x=>x.kind),["reach","hold","place"]);assert.deepEqual(dressing.interactions.map(x=>x.targetId),["auto-shirt","auto-pants","auto-basket"]);
 const help=resolveSceneChoreography(scene("offer-help"));assert.equal(help.interactions[0].actorId,"mom");assert.equal(help.interactions[0].targetType,"character");
});
test("explicit storyboard props and interactions remain authoritative",()=>{
 const d=scene("celebrate"),props=[{id:"my-prop",kind:"book",x:50,y:50,scale:1,color:"#ffffff"}],interactions=[{id:"my-action",kind:"point",actorId:"mom",targetType:"prop",targetId:"my-prop"}];d.props=props;d.interactions=interactions;const plan=resolveSceneChoreography(d);assert.equal(plan.props,props);assert.equal(plan.interactions,interactions);
});
test("supports partial overrides without discarding authored fields",()=>{
 const d=scene("talk");d.props=[{id:"manual-book",kind:"book",x:50,y:50,scale:1,color:"#ffffff"}];const plan=resolveSceneChoreography(d);assert.equal(plan.props,d.props);assert.equal(plan.interactions.length,2);assert.ok(plan.interactions.every(x=>x.targetId!=="auto-book"));
});
test("falls back safely when only one actor role exists",()=>{
 const d=scene("offer-help");d.characters=[{id:"only-child",role:"child",x:50,y:60}];const plan=resolveSceneChoreography(d);assert.ok(plan.interactions.every(x=>x.actorId==="only-child"&&x.targetType==="prop"));
});
test("stages interaction progress in stable sequential windows",()=>{
 const a=getChoreographyProgress(20,0,3,150),b=getChoreographyProgress(20,1,3,150),c=getChoreographyProgress(90,1,3,150);assert.ok(a>b);assert.equal(b,0);assert.ok(c>0);assert.equal(getChoreographyProgress(200,2,3,150),1);
});
