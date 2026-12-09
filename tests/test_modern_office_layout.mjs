import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";

const source = fs.readFileSync(new URL("../public/js/modern-office-layout.js", import.meta.url), "utf8");

test("modern office is a three-floor cutaway with an open rooftop", async () => {
  assert.match(source, /const floorY = \[0, 4\.25, 8\.5\]/);
  assert.match(source, /const roof=floorY\[2\]\+4\.25/);
  assert.ok(source.includes("ROOFTOP GARDEN · OPEN AIR"));
  assert.ok(source.includes("for(const y of floorY)"));
  const module = await import("data:text/javascript;base64," + Buffer.from(source).toString("base64"));
  assert.equal(typeof module.buildModernOffice, "function");
  assert.ok(Object.isFrozen(module.OFFICE_WORKSTATION_LAYOUT));
  assert.equal(module.OFFICE_WORKSTATION_LAYOUT.length, 12);
  const seats = module.OFFICE_WORKSTATION_LAYOUT;
  assert.deepEqual(seats.slice(0, 9).map((seat) => seat[3]), Array(9).fill(4.25),
    "all nine department workstations must be on the department floor");
  assert.deepEqual(seats.slice(9).map((seat) => seat[3]), [8.5, 8.5, 8.5],
    "coordination, archive/analytics and CEO workstations must be on the upper floor");
  assert.deepEqual(seats.slice(0, 3).map((seat) => seat[0]), [-14, -11, -8],
    "research desks must stay inside the west suite");
  assert.deepEqual(seats.slice(3, 6).map((seat) => seat[0]), [-3, 0, 3],
    "production desks must stay inside the central suite");
  assert.deepEqual(seats.slice(6, 9).map((seat) => seat[0]), [8, 11, 14],
    "quality-control desks must stay inside the east suite");
  assert.deepEqual(seats[11], [10, -4, Math.PI, 8.5],
    "the CEO workstation must remain in the separate executive suite");
});

test("essential rooms and circulation are separated by floor", () => {
  for (const room of ["RESEPSIONIS", "LOUNGE TAMU", "RUANG RAPAT · 13 KURSI", "MUSHOLLA", "WUDHU", "TOILET", "RUANG SERVER", "KAFE & PANTRY", "RISET & PENGEMBANGAN", "STUDIO PRODUKSI", "QUALITY CONTROL", "RUANG CEO", "KOORDINASI", "ARSIP & ANALITIK", "LIFT", "TANGGA TERBUKA"]) {
    assert.ok(source.includes(room), "missing designed room: " + room);
  }
  assert.ok(source.includes("const seats="));
  assert.ok(source.includes("WK.push([x+seatOffset.x,z+seatOffset.z,rot,y])"), "employee positions sit behind desks rather than inside them");
  assert.ok(source.includes("const PR=Array.from"), "prayer rows are generated separately from the building foliage");
  assert.ok(source.includes("Math.atan2(-Math.cos(a),-Math.sin(a))"), "meeting chairs face the table centre rather than away from it");
});

test("layout provides 12 floor-aware workstations and screens", () => {
  assert.ok(source.includes("const WK=[],SC=[],POS=[]"));
  assert.ok(source.includes("POS.push(new THREE.Vector3(x+monitorOffset.x,y+monitorOffset.y,z+monitorOffset.z))"));
  assert.ok(source.includes("scr.position.set(0,1.55,.99);scr.rotation.y=Math.PI;desk.add(scr);SC.push(scr)"), "workflow screens face the employee and remain attached to the desk");
  assert.ok(source.includes("return {MX,PR,IMAM,RS,WK,POS,SC,levels:floorY,roofY:roof}"));
});

test("public office uses the exterior-reference campus renderer", () => {
  const campus = fs.readFileSync(new URL("../public/js/albiruni-campus-v2.js", import.meta.url), "utf8");
  const page = fs.readFileSync(new URL("../public/office.html", import.meta.url), "utf8");
  assert.match(page, /from "\/js\/albiruni-campus-v2\.js/);
  assert.ok(campus.includes("public/assets/exterior/exterior.jpg"),
    "the facade implementation must identify its uploaded architectural reference");
  assert.ok(campus.includes("ALBIRUNI STUDIO"));
  assert.ok(campus.includes("13.18"), "the glazed street-facing elevation must be present");
  assert.ok(campus.includes("for(let i=0;i<13;i++)"),
    "timber fins should repeat along the west facade");
  assert.ok(campus.includes("mesh(38,.18,8.0,0x9ca69c,0,-.09,17.5)"),
    "the entrance garden and approach must sit on a continuous forecourt");
  assert.ok(page.includes("const seat=[10,0,3,7,4,8,5,6,2,11,9,1]"),
    "employee roles must be assigned to their correct department or executive room");
  assert.ok(campus.includes("[-3,-5,0,y1],[-1,-5,0,y1],[1,-5,0,y1],[3,-5,0,y1]"),
    "four production workstations must fit inside the central suite");
});


test("human V3 supports explicit male/female silhouette variation without guessing identity", () => {
  const engine = fs.readFileSync(new URL("../public/js/virtual-office-engine.js", import.meta.url), "utf8");
  assert.match(engine, /gender==="female"\?\{shoulders:\.94,waist:\.88,hips:1\.08\}/);
  assert.match(engine, /gender==="male"\?\{shoulders:1\.07,waist:1\.0,hips:\.98\}/);
  assert.ok(engine.includes('gender="neutral"'), "neutral silhouette remains the default");
  assert.ok(engine.includes("const torsoProfile="), "body silhouette is shaped at the torso, not only by clothing color");
  assert.ok(engine.includes("arm.position.set(side*shoulderSpan"), "shoulder placement follows the selected silhouette");
  assert.ok(engine.includes("hairStyle%5===4"), "the fifth employee hairstyle must have a distinct tied-back silhouette");
  assert.ok(engine.includes("hairStyle%5===3"), "all hairstyle variants use the same five-style selector");
  assert.ok(engine.includes("Palm, four separated fingers"), "hands must include a palm and separated fingers");
  assert.ok(engine.includes("const thumb=ell(fore,skin"), "hands must include a thumb form");
  assert.ok(engine.includes("Ear rims and inner folds"), "the face must include shaped ears");
  assert.ok(engine.includes("Separate upper and lower lip volumes"), "the face must define distinct lip volumes");
});

test("seated employee activity animates coordinated typing arms and wrists", () => {
  const page = fs.readFileSync(new URL("../public/office.html", import.meta.url), "utf8");
  assert.ok(page.includes('c.pose==="seated"?-1.02:-.9'),
    "working seated employees should reach toward the keyboard");
  assert.ok(page.includes("const wrist=active&&c.pose===\"seated\""),
    "typing should include subtle wrist articulation");
  assert.ok(page.includes("const side=j===0?-1:1"),
    "typing arm roll should be mirrored across left and right arms");
});

test("CEO office walking uses alternating swing legs and counter-swing arms", () => {
  const page = fs.readFileSync(new URL("../private/ceo-dashboard.html", import.meta.url), "utf8");
  assert.ok(page.includes("const gait=a.walk&&!reduce"), "walking gait respects reduced motion");
  assert.ok(page.includes("Math.sin(phase+j*Math.PI)"), "legs alternate their swing phase");
  assert.ok(page.includes("m.rotation.z"), "arms counter-swing with subtle shoulder roll");
  assert.ok(page.includes("const lift=Math.max(0,swing)"), "only the swing phase lifts the lower leg");
});

test("seated characters blend to standing gait while moving and return to seated pose", () => {
  const page = fs.readFileSync(new URL("../private/ceo-dashboard.html", import.meta.url), "utf8");
  assert.ok(page.includes('poseBlend:o.pose==="seated"?1:0'),
    "seated employees begin in their seated pose");
  assert.ok(page.includes('poseTarget=a.pose==="seated"&&!gait?1:0'),
    "movement transitions seated employees toward a standing gait");
  assert.ok(page.includes("a.hip.position.y=.52-.10*a.poseBlend"),
    "hip height follows the seated-to-standing transition");
  assert.ok(page.includes("leg.restUpper*a.poseBlend+walkUpper*(1-a.poseBlend)"),
    "leg joints blend smoothly between seated rest and walking");
});

test("walking feet use articulated shoe pivots to keep soles level", () => {
  const engine = fs.readFileSync(new URL("../public/js/virtual-office-engine.js", import.meta.url), "utf8");
  const page = fs.readFileSync(new URL("../private/ceo-dashboard.html", import.meta.url), "utf8");
  assert.ok(engine.includes("const foot=new THREE.Group();foot.position.set(0,-.17,0)"),
    "each lower leg has a dedicated foot pivot");
  assert.ok(engine.includes("legs.push({upper,lower,foot,restUpper:0,restLower:0})"),
    "the animation receives the articulated foot pivot");
  assert.ok(page.includes("leg.foot.rotation.x"),
    "walking animation counter-rotates the foot to keep the sole approximately level");
});
test("both office views animate subtle eye blinks from the shared Human V3 meshes", () => {
  const engine = fs.readFileSync(new URL("../public/js/virtual-office-engine.js", import.meta.url), "utf8");
  const publicPage = fs.readFileSync(new URL("../public/office.html", import.meta.url), "utf8");
  const ceoPage = fs.readFileSync(new URL("../private/ceo-dashboard.html", import.meta.url), "utf8");
  assert.ok(engine.includes("eyes.push({sclera,iris:irisMesh,pupil:pupilMesh})"),
    "Human V3 exposes both eye components");
  assert.ok(engine.includes("legs,eyes,pose,characterVersion"),
    "Human V3 returns eye references to both views");
  assert.ok(publicPage.includes("e.sclera.scale.y=.038*blink"),
    "public office view animates eye closure");
  assert.ok(ceoPage.includes("e.sclera.scale.y=.038*blink"),
    "CEO office view animates eye closure");
});
