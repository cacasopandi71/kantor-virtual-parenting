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

test("reads Indonesian negation and avoids generating the prohibited parent action",()=>{
 const d={...scene("offer-help"),caption:"Jangan langsung membantu anak. Beri waktu agar ia mencoba sendiri."};
 const plan=resolveSceneChoreography(d);
 assert.equal(plan.semantic.action,"observe-child");
 assert.equal(plan.semantic.negationDetected,true);
 assert.equal(plan.semantic.observeParent,true);
 assert.ok(plan.interactions.some(x=>x.actorId==="mom"&&x.targetType==="character"&&x.targetId==="kid"));
 assert.ok(!plan.interactions.some(x=>x.actorId==="mom"&&x.kind==="assist"));
});
test("does not turn a negated choice into a positive reach gesture",()=>{
 const choice=resolveSceneChoreography({...scene("choose-clothes"),caption:"Jangan memilihkan pakaian untuk anak; biarkan ia mencoba."});
 assert.equal(choice.semantic.action,"practice-dressing");
 assert.ok(!choice.interactions.some(x=>x.kind==="reach"&&x.actorId==="mom"));
});
test("uses sentence context to select relevant props instead of the broad action default",()=>{
 const learning=resolveSceneChoreography({...scene("observe-child"),caption:"Orang tua mendampingi anak belajar membaca huruf."});
 assert.deepEqual(learning.props.map(x=>x.kind),["book"]);
 const play=resolveSceneChoreography({...scene("talk"),caption:"Biarkan anak bermain dengan balok dan mainan."});
 assert.deepEqual(play.props.map(x=>x.kind),["toy"]);
});
test("recognizes conditional help and causal effects without losing their intent",()=>{
 const conditional=resolveSceneChoreography({...scene("talk"),caption:"Jika anak meminta bantuan saat kesulitan, tawarkan bantuan seperlunya."});
 assert.equal(conditional.semantic.relation.relation,"condition");
 assert.equal(conditional.semantic.action,"offer-help");
 const effect=resolveSceneChoreography({...scene("talk"),caption:"Akibatnya anak menangis dan menolak melanjutkan tugas."});
 assert.equal(effect.semantic.relation.relation,"effect");
});
test("tracks sequence and previous-sentence linkage for ordered scenes",()=>{
 const d={...scene("practice-dressing"),caption:"Setelah itu, anak mencoba sendiri."};
 const plan=resolveSceneChoreography(d,{previousCaption:"Orang tua memberi dua pilihan pakaian."});
 assert.equal(plan.semantic.relation.relation,"sequence");
 assert.equal(plan.semantic.relation.linksToPrevious,true);
 assert.equal(plan.semantic.context,"general-parenting");
});
test("manual props and interactions remain authoritative under semantic overrides",()=>{
 const d={...scene("offer-help"),caption:"Jangan langsung membantu; beri waktu.",props:[{id:"custom-book",kind:"book",x:50,y:50,scale:1,color:"#ffffff"}],interactions:[{id:"manual",kind:"point",actorId:"mom",targetType:"prop",targetId:"custom-book"}]};
 const plan=resolveSceneChoreography(d);
 assert.equal(plan.semantic.action,"observe-child");
 assert.equal(plan.props,d.props);
 assert.equal(plan.interactions,d.interactions);
});
