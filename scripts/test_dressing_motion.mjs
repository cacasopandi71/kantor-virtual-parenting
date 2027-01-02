import test from "node:test";
import assert from "node:assert/strict";
import { getSleeveInsertionPose } from "../remotion/dressing-motion.mjs";

test("hand approaches the sleeve opening before contact", () => {
  const start=getSleeveInsertionPose(0), near=getSleeveInsertionPose(23);
  assert.equal(start.phase,"approach"); assert.equal(start.contact,false);
  assert.ok(near.handX>start.handX); assert.ok(near.handX<466); assert.equal(getSleeveInsertionPose(24).handX,466); assert.equal(getSleeveInsertionPose(24).phase,"contact");
});
test("contact is established before insertion starts", () => {
  const contact=getSleeveInsertionPose(30), entering=getSleeveInsertionPose(60);
  assert.equal(contact.contact,true); assert.equal(contact.insertion,0);
  assert.ok(entering.handX>contact.handX); assert.ok(entering.handX<520); assert.ok(entering.insertion>0&&entering.insertion<1);
});
test("insertion progresses monotonically and finishes with sleeve occlusion", () => {
  const samples=[42,54,66,78,90,96].map(getSleeveInsertionPose);
  assert.deepEqual(samples.map(p=>p.insertion),[...samples.map(p=>p.insertion)].sort((a,b)=>a-b));
  const settled=getSleeveInsertionPose(110);
  assert.equal(settled.phase,"settle"); assert.equal(settled.insertion,1); assert.equal(settled.occlusion,1);
  assert.ok(settled.handX>=518&&settled.handX<=522);
});
test("elbow and hand stay inside the intended scene coordinates", () => {
  for(const frame of [0,24,42,60,96,150]){
    const p=getSleeveInsertionPose(frame);
    assert.ok(p.handX>=430&&p.handX<=522); assert.ok(p.elbowX>=430&&p.elbowX<=450);
    assert.ok(p.handY>=294&&p.handY<=298);
  }
});
