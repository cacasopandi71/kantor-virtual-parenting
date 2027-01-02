import test from "node:test";
import assert from "node:assert/strict";
import {getInteractionFrame,resolveInteractionTarget,resolvePropCarrier} from "../remotion/engine/interaction_profiles.mjs";
import {getGripHandProfile} from "../remotion/engine/hand_profiles.mjs";
const chars=[{id:"child",x:20,y:50},{id:"parent",x:80,y:50}],props=[{id:"shirt",x:55,y:42}];
test("resolves prop and character targets without changing coordinates",()=>{assert.deepEqual(resolveInteractionTarget({actorId:"child",targetType:"prop",targetId:"shirt"},chars,props),{actor:{x:20,y:50},target:{x:55,y:42},receiver:null});assert.equal(resolveInteractionTarget({actorId:"child",targetType:"character",targetId:"parent"},chars,props).target.x,80);});
test("returns deterministic bounded interaction frame data",()=>{const a=getInteractionFrame("reach",24,0.7,chars[0],props[0]),b=getInteractionFrame("reach",24,0.7,chars[0],props[0]);assert.deepEqual(a,b);assert.equal(a.progress,0.7);assert.ok(a.opacity>=0&&a.opacity<=1);assert.equal(getInteractionFrame("unknown",0),null);});
test("safely handles missing actor or target",()=>{assert.equal(resolveInteractionTarget({actorId:"missing",targetType:"prop",targetId:"shirt"},chars,props),null);assert.equal(resolveInteractionTarget({actorId:"child",targetType:"prop",targetId:"missing"},chars,props),null);});
test("hand advances from rest to target and records contact",()=>{const early=getInteractionFrame("reach",10,0.1,chars[0],props[0]),late=getInteractionFrame("reach",50,0.8,chars[0],props[0]);assert.ok(late.handX>early.handX);assert.ok(late.contact);assert.equal(late.phase,"handoff");assert.ok(Math.abs(late.handLocalX)<=210);});
test("hold attaches prop to the moving hand after contact",()=>{const approach=getInteractionFrame("hold",20,0.2,chars[0],props[0]),held=getInteractionFrame("hold",80,0.7,chars[0],props[0]);assert.equal(approach.attached,false);assert.equal(held.attached,true);assert.ok(Math.abs(held.propX-held.handX)<0.001);assert.ok(held.handX<props[0].x);assert.equal(held.grip,1);});
test("place releases the prop at its landing point",()=>{const carrying=getInteractionFrame("place",80,0.75,chars[0],props[0]),released=getInteractionFrame("place",100,1,chars[0],props[0]);assert.equal(carrying.attached,true);assert.equal(released.released,true);assert.equal(released.attached,false);assert.ok(released.propX<props[0].x);});
test("leftward targets select the actor left hand",()=>{const motion=getInteractionFrame("reach",10,0.8,chars[1],props[0]);assert.equal(motion.handSide,-1);assert.ok(motion.handLocalX<0);});
const receiver={x:80,y:50};
test("handoff resolves a distinct receiver while preserving the v1 target contract",()=>{const result=resolveInteractionTarget({id:"give",kind:"hold",actorId:"child",targetType:"prop",targetId:"shirt",handoffToId:"parent"},chars,props);assert.deepEqual(result,{actor:{x:20,y:50},target:{x:55,y:42},receiver:{x:80,y:50}});assert.equal(resolveInteractionTarget({actorId:"child",targetType:"prop",targetId:"shirt",handoffToId:"missing"},chars,props),null);assert.equal(resolveInteractionTarget({actorId:"child",targetType:"prop",targetId:"shirt",handoffToId:"child"},chars,props),null);});
test("handoff closes giver grip and receiver reaches the same transfer point",()=>{const early=getInteractionFrame("hold",30,0.15,chars[0],props[0],receiver),gripped=getInteractionFrame("hold",60,0.35,chars[0],props[0],receiver),approach=getInteractionFrame("hold",75,0.65,chars[0],props[0],receiver),ready=getInteractionFrame("hold",82,0.76,chars[0],props[0],receiver);assert.equal(early.attached,false);assert.equal(gripped.attached,true);assert.equal(gripped.grip,1);assert.ok(approach.receiverMotion.handX>ready.receiverMotion.handX);assert.equal(ready.receiverMotion.response,true);assert.ok(Math.abs(ready.handX-ready.receiverMotion.handX)<0.001);});
test("handoff transfers prop ownership without a position jump",()=>{const before=getInteractionFrame("hold",90,0.83,chars[0],props[0],receiver),after=getInteractionFrame("hold",91,0.85,chars[0],props[0],receiver),settled=getInteractionFrame("hold",100,1,chars[0],props[0],receiver);assert.equal(before.receiverMotion.attached,false);assert.equal(after.receiverMotion.attached,true);assert.equal(after.attached,true);assert.ok(Math.abs(after.propX-before.propX)<3);assert.equal(settled.receiverMotion.grip,1);assert.equal(settled.receiverMotion.response,true);assert.ok(settled.propX>props[0].x);});
test("handoff is deterministic and does not mutate character or prop source data",()=>{const before=JSON.stringify({chars,props});const a=getInteractionFrame("hold",91,0.85,chars[0],props[0],receiver),b=getInteractionFrame("hold",91,0.85,chars[0],props[0],receiver);assert.deepEqual(a,b);assert.equal(JSON.stringify({chars,props}),before);});

test("hand perspective scale stays bounded and follows stage depth",()=>{const near=getInteractionFrame("reach",30,0.8,{x:30,y:65},{x:48,y:75});const far=getInteractionFrame("reach",30,0.8,{x:30,y:35},{x:48,y:20});assert.ok(near.perspectiveScale>far.perspectiveScale);assert.ok(near.perspectiveScale>=0.82&&near.perspectiveScale<=1.14);assert.ok(Math.abs(near.bodyLean)<=0.16);});
test("receiver hand perspective and body response remain synchronized after transfer",()=>{const motion=getInteractionFrame("hold",96,0.9,chars[0],props[0],receiver);assert.ok(motion.receiverMotion.perspectiveScale>=0.82&&motion.receiverMotion.perspectiveScale<=1.14);assert.equal(motion.receiverMotion.response,true);assert.equal(motion.receiverMotion.attached,true);assert.ok(Number.isFinite(motion.receiverMotion.bodyLean));});
test("handoff geometry remains stable for reversed direction and close spacing",()=>{const closeLeft={x:42,y:48},closeRight={x:51,y:49},target={x:46,y:44};const leftToRight=getInteractionFrame("hold",90,0.85,closeLeft,target,closeRight);const rightToLeft=getInteractionFrame("hold",90,0.85,closeRight,target,closeLeft);for(const sample of [leftToRight,rightToLeft]){assert.ok(Number.isFinite(sample.propX)&&Number.isFinite(sample.propY));assert.ok(Number.isFinite(sample.receiverMotion.handLocalX));assert.ok(Math.abs(sample.propX-sample.receiverMotion.handX)<0.001);}});

test("quintic reach easing starts and ends with near-zero discrete velocity",()=>{const samples=[0,0.001,0.002,0.998,0.999,1].map(t=>getInteractionFrame("reach",10,t,chars[0],props[0]));const startDelta=Math.abs(samples[1].handX-samples[0].handX),endDelta=Math.abs(samples[5].handX-samples[4].handX);assert.ok(startDelta<0.01);assert.ok(endDelta<0.01);});
test("receiver emotional response ramps continuously rather than switching on abruptly",()=>{const a=getInteractionFrame("hold",70,0.68,chars[0],props[0],receiver),b=getInteractionFrame("hold",71,0.72,chars[0],props[0],receiver),c=getInteractionFrame("hold",72,0.76,chars[0],props[0],receiver);assert.ok(a.receiverMotion.responseIntensity<b.receiverMotion.responseIntensity);assert.ok(b.receiverMotion.responseIntensity<c.receiverMotion.responseIntensity);assert.ok(a.receiverMotion.responseIntensity>=0&&c.receiverMotion.responseIntensity<=1);});
test("handoff wrist orientation and body lean stay finite and bounded across adjacent frames",()=>{for(let frame=0;frame<=100;frame++){const p=frame/100,m=getInteractionFrame("hold",frame,p,chars[0],props[0],receiver);assert.ok(Number.isFinite(m.handRotation));assert.ok(Math.abs(m.handRotation)<=24);assert.ok(Number.isFinite(m.bodyLean));assert.ok(m.receiverMotion===null||Number.isFinite(m.receiverMotion.handRotation));}});
test("grip release and object ownership remain continuous around transfer boundary",()=>{const a=getInteractionFrame("hold",83,0.83,chars[0],props[0],receiver),b=getInteractionFrame("hold",84,0.84,chars[0],props[0],receiver),c=getInteractionFrame("hold",85,0.85,chars[0],props[0],receiver);assert.ok(Math.abs(b.propX-a.propX)<2);assert.ok(Math.abs(c.propX-b.propX)<2);assert.ok(a.grip>=0&&a.grip<=1);assert.ok(b.receiverMotion.grip>=0&&b.receiverMotion.grip<=1);});


test("latest active interaction takes ownership when multiple interactions target the same prop",()=>{
 const earlier={item:{targetType:"prop",targetId:"shirt",kind:"hold"},motion:{attached:true,released:false,propX:62,propY:68}};
 const laterApproach={item:{targetType:"prop",targetId:"shirt",kind:"place"},motion:{attached:false,released:false,propX:58,propY:55}};
 const laterPlace={item:{targetType:"prop",targetId:"shirt",kind:"place"},motion:{attached:true,released:false,propX:63,propY:67}};
 assert.equal(resolvePropCarrier([earlier,laterApproach],"shirt"),earlier,"previous owner retains prop until the next interaction establishes contact");
 assert.equal(resolvePropCarrier([earlier,laterPlace],"shirt"),laterPlace,"later place interaction supersedes the previous hold");
});
test("latest released interaction remains authoritative after placement",()=>{
 const earlier={item:{targetType:"prop",targetId:"shirt"},motion:{attached:true,released:false,propX:62,propY:68}};
 const released={item:{targetType:"prop",targetId:"shirt"},motion:{attached:false,released:true,propX:63,propY:67}};
 const other={item:{targetType:"prop",targetId:"pants"},motion:{attached:true,released:false}};
 assert.equal(resolvePropCarrier([earlier,other,released],"shirt"),released);
 assert.equal(resolvePropCarrier([],"shirt"),null);
 assert.equal(resolvePropCarrier([earlier],"unknown"),null);
});

test("anatomical grip profile curls fingers and opposes thumb progressively",()=>{
 const open=getGripHandProfile(0,0),partial=getGripHandProfile(0.5,8),closed=getGripHandProfile(1,24);
 assert.equal(open.contact,false);assert.equal(partial.contact,true);assert.equal(closed.contact,true);
 assert.ok(open.curl<partial.curl&&partial.curl<closed.curl);
 assert.ok(open.thumbOpposition<partial.thumbOpposition&&partial.thumbOpposition<closed.thumbOpposition);
 assert.ok(open.fingerSpread>closed.fingerSpread);
 assert.ok(closed.palmScale>open.palmScale);
 assert.ok(closed.fingerLength>open.fingerLength);
 assert.ok(closed.fingerWidth>open.fingerWidth);
 assert.ok(closed.palmWidth>open.palmWidth&&closed.palmHeight>open.palmHeight);
 assert.ok(open.pinchGap>closed.pinchGap);
 assert.equal(closed.rotation,24);
});
test("grip profile clamps invalid and out-of-range inputs to safe finite geometry",()=>{
 const low=getGripHandProfile(-5,-90),high=getGripHandProfile(5,90),invalid=getGripHandProfile(Number.NaN,Number.NaN);
 assert.equal(low.curl,0);assert.equal(low.rotation,-24);
 assert.equal(high.curl,0.88);assert.equal(high.rotation,24);
 assert.equal(invalid.curl,0);assert.equal(invalid.rotation,0);
 for(const p of [low,high,invalid]) for(const value of Object.values(p)) if(typeof value==="number") assert.ok(Number.isFinite(value));
});
test("finger grip and prop contact remain stable across adjacent handoff samples",()=>{
 const samples=[0.18,0.24,0.32,0.48,0.7,0.9,1].map(grip=>getGripHandProfile(grip,6));
 for(let i=1;i<samples.length;i++){assert.ok(samples[i].curl>=samples[i-1].curl);assert.ok(samples[i].thumbOpposition>=samples[i-1].thumbOpposition);}
 assert.ok(samples.every(p=>p.contact));
});

test("readable grip geometry keeps four fingers separated and closes thumb pinch",()=>{
 const open=getGripHandProfile(0),gripping=getGripHandProfile(0.65),closed=getGripHandProfile(1);
 assert.equal(open.contact,false);assert.equal(gripping.contact,true);
 assert.ok(open.fingerSpread>gripping.fingerSpread);
 assert.ok(gripping.pinchGap<open.pinchGap);
 assert.ok(closed.pinchGap<=0.001);
 assert.ok([open,gripping,closed].every(p=>p.fingerLength>=7&&p.fingerWidth>=1.9&&p.palmWidth>=6.4));
});
