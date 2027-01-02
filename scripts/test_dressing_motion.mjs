import test from "node:test";
import assert from "node:assert/strict";
import { getSleeveInsertionPose } from "../remotion/dressing-motion.mjs";

test("hand approaches sleeve before making contact", () => {
  const start=getSleeveInsertionPose(0), near=getSleeveInsertionPose(23), contact=getSleeveInsertionPose(24);
  assert.equal(start.phase,"approach"); assert.equal(start.contact,false);
  assert.ok(near.handX>start.handX&&near.handX<466);
  assert.equal(contact.phase,"contact"); assert.equal(contact.handX,466);
});
test("contact precedes smooth insertion and fabric begins to pull", () => {
  const contact=getSleeveInsertionPose(30), entering=getSleeveInsertionPose(60);
  assert.equal(contact.insertion,0); assert.equal(contact.occlusion,0);
  assert.ok(entering.insertion>0&&entering.insertion<1);
  assert.ok(entering.fabricPull>contact.fabricPull);
});
test("palm, wrist and finger articulation changes progressively", () => {
  const early=getSleeveInsertionPose(45), middle=getSleeveInsertionPose(72), late=getSleeveInsertionPose(96);
  assert.ok(early.fingerSpread>middle.fingerSpread&&middle.fingerSpread>late.fingerSpread);
  assert.ok(early.fingerCurl<middle.fingerCurl&&middle.fingerCurl<late.fingerCurl);
  assert.ok(early.wristAngle!==late.wristAngle);
});
test("cloth folds and cuff compression track hand insertion", () => {
  const contact=getSleeveInsertionPose(30), mid=getSleeveInsertionPose(72), settled=getSleeveInsertionPose(110);
  assert.ok(mid.sleeveFold>contact.sleeveFold);
  assert.ok(settled.cuffCompression>mid.cuffCompression);
  assert.equal(settled.cuffCompression,1);
});
test("occlusion grows gradually as the hand enters the sleeve", () => {
  const values=[42,48,54,60,66,72,78,84,90,96].map(f=>getSleeveInsertionPose(f).occlusion);
  assert.deepEqual(values,[...values].sort((a,b)=>a-b));
  assert.equal(getSleeveInsertionPose(42).occlusion,0);
  assert.equal(getSleeveInsertionPose(96).occlusion,1);
});
test("elbow, wrist and hand remain within scene bounds", () => {
  for(const frame of [0,24,42,60,96,110,150]){
    const p=getSleeveInsertionPose(frame);
    assert.ok(p.handX>=430&&p.handX<=522); assert.ok(p.elbowX>=420&&p.elbowX<=450);
    assert.ok(p.handY>=292&&p.handY<=302); assert.ok(p.fingerSpread>=1.79&&p.fingerSpread<=7.01);
  }
});
test("elbow flex peaks during insertion and relaxes at the settled pose", () => {
  const contact=getSleeveInsertionPose(42), middle=getSleeveInsertionPose(69), settled=getSleeveInsertionPose(120);
  assert.equal(contact.elbowFlex,0);
  assert.ok(middle.elbowFlex>contact.elbowFlex);
  assert.ok(settled.elbowFlex<0.01);
  assert.ok(middle.elbowY>contact.elbowY);
});
test("grip closes with thumb opposition and palm compression", () => {
  const contact=getSleeveInsertionPose(30), middle=getSleeveInsertionPose(78), settled=getSleeveInsertionPose(110);
  assert.ok(contact.gripClosure<middle.gripClosure);
  assert.ok(middle.gripClosure<settled.gripClosure);
  assert.ok(contact.thumbOpposition<middle.thumbOpposition);
  assert.ok(middle.palmCompression<settled.palmCompression);
  assert.equal(settled.gripClosure,1);
});
test("fabric stretch and twist remain coupled to insertion without overshoot", () => {
  const frames=[42,54,66,78,90,96].map(f=>getSleeveInsertionPose(f));
  assert.ok(frames[2].fabricTwist>frames[0].fabricTwist);
  assert.ok(frames[2].fabricTwist>frames[5].fabricTwist);
  for(const p of frames){
    assert.ok(p.sleeveStretch>=0&&p.sleeveStretch<=1);
    assert.ok(p.fabricTwist>=0&&p.fabricTwist<=0.66);
  }
});
test("legacy P0.9.10-P0.9.12 pose fields remain available", () => {
  const p=getSleeveInsertionPose(72);
  for(const key of ["phase","handX","handY","elbowX","elbowY","insertion","contact","occlusion","wristAngle","fingerSpread","fingerCurl","fabricPull","sleeveFold","cuffCompression"]){
    assert.ok(Object.hasOwn(p,key),`missing compatibility field: ${key}`);
  }
});
