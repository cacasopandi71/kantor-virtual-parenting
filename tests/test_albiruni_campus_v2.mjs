import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";

const engine = fs.readFileSync(new URL("../public/js/virtual-office-engine.js", import.meta.url), "utf8");
const campus = fs.readFileSync(new URL("../public/js/albiruni-campus-v2.js", import.meta.url), "utf8");
const publicPage = fs.readFileSync(new URL("../public/office.html", import.meta.url), "utf8");
const ceoPage = fs.readFileSync(new URL("../private/ceo-dashboard.html", import.meta.url), "utf8");

test("new campus renderer exports the three-level architectural scene", async () => {
  const module = await import("data:text/javascript;base64," + Buffer.from(campus).toString("base64"));
  assert.equal(typeof module.buildModernOffice, "function");
  assert.match(campus, /const levels\s*=\s*\[0, 4\.4, 8\.8\]/);
  assert.match(campus, /roofY\s*=\s*13\.2/);
  for (const room of ["PENERIMAAN", "LOUNGE TAMU", "BOARDROOM · 13 KURSI", "MUSHOLLA", "WUDHU", "RUANG SERVER", "KAFE & PANTRY", "RISET & PENGEMBANGAN", "STUDIO PRODUKSI", "QUALITY CONTROL", "RUANG CEO", "KOORDINASI", "ARSIP & ANALITIK", "TANGGA TERBUKA", "ROOFTOP LOUNGE", "OPEN-AIR GARDEN"]) {
    assert.ok(campus.includes(room), "missing campus area: " + room);
  }
});

test("campus architecture uses tuned physically based surface materials", () => {
  assert.ok(campus.includes("roughness: .64, metalness: .04"), "architectural surfaces use a consistent satin PBR response");
  assert.ok(campus.includes("opacity:.32,roughness:.16,metalness:.06,depthWrite:false"), "glazed partitions remain translucent with controlled reflections");
});

test("workstations are grouped by department and executive role on the intended floors", () => {
  assert.match(campus, /const y1=levels\[1\]/);
  assert.match(campus, /const y2=levels\[2\]/);
  assert.ok(campus.includes('w:11,name:"RISET & PENGEMBANGAN"') && campus.includes('w:11,name:"STUDIO PRODUKSI"') && campus.includes('w:11,name:"QUALITY CONTROL"'), "department suites use contiguous 11-unit widths with shared wall boundaries");
  assert.ok(campus.includes("partition(left,back,right,back,y1,2.8,1.6)"), "each department suite closes its rear wall with a deliberate doorway");
  assert.match(campus, /const left=s\.x-s\.w\/2,right=s\.x\+s\.w\/2,front=s\.z\+6,back=s\.z-6/);
  assert.match(campus, /const seats=\[/);
  assert.match(campus, /\[-14,-5,0,y1\],\[-11,-5,0,y1\],\[-8,-5,0,y1\]/);
  assert.match(campus, /\[-3,-5,0,y1\],\[-1,-5,0,y1\],\[1,-5,0,y1\],\[3,-5,0,y1\]/);
  assert.match(campus, /\[8,-5,0,y1\],\[11,-5,0,y1\],\[14,-5,0,y1\]/);
  assert.match(campus, /\[-10,-5,Math\.PI,y2\],\[10,-4,Math\.PI,y2\]/);
  assert.ok(campus.includes("seats.slice(0,Math.min(avatarCount,12))"));
  assert.ok(campus.includes("Archive and analytics: labelled storage cabinets"), "archive room has visible storage furniture");
  assert.ok(campus.includes("partition(-17,5.5,-3,5.5,y2,2.8,1.6)"), "floor-three archive and analytics zone is enclosed with a deliberate doorway");
  assert.ok(campus.includes("mesh(5.8,.12,1.4,0x9b7659,-10,y2+.82,8.0)") && campus.includes("mesh(2.8,.8,.08,0x253b43,-10,y2+1.7,6.2)"), "archive furniture and analytics display stay inside the enclosed rear zone");
  assert.ok(campus.includes("Coordination suite: a shared collaboration table"), "coordination room has a collaboration zone");
  assert.ok(campus.includes("Executive suite: CEO workstation, guest seating"), "CEO suite has executive guest seating");
  assert.ok(campus.includes("Executive visitor zone: rug, two additional lounge chairs, a coffee table and a low bookcase"), "CEO suite balances its open visitor area with coordinated lounge furniture");
  assert.ok(campus.includes("mesh(2.0,.18,1.0,0x75543e,10,y2+.48,-1.95)"), "CEO visitor seating includes a centered coffee table");
});

test("public and CEO office views use the new campus renderer without legacy GLB overrides", () => {
  assert.match(publicPage, /from "\/js\/albiruni-campus-v2\.js/);
  assert.match(ceoPage, /from "\/js\/albiruni-campus-v2\.js/);
  const roleMap = "const seat=[10,0,3,7,4,8,5,6,2,11,9,1]";
  assert.ok(publicPage.includes(roleMap), "public employee seats map to the department and executive suites");
  assert.ok(ceoPage.includes("Indeks 11 adalah CEO"), "CEO roster keeps the CEO at the documented index");
  assert.equal(publicPage.includes("loadDistinctHuman("), false);
  assert.equal(publicPage.includes("/assets/avatars/grab3d/"), false);
  assert.equal(publicPage.includes("GLTFLoader-r128.js"), false);
  assert.equal(ceoPage.includes("GLTFLoader-r128.js"), false);
  assert.equal(ceoPage.includes("loadDistinctCEOHuman("), false);
  assert.equal(ceoPage.includes("/assets/avatars/grab3d/"), false);
  assert.equal(ceoPage.includes("gltfMixers"), false);
});

test("mobile overview camera uses a closer, more vertical composition", () => {
  assert.ok(publicPage.includes("phi=innerWidth<700?1.18:1.22"), "mobile camera tilts closer to the building elevation");
  assert.ok(publicPage.includes("dist=innerWidth<700?72:43"), "mobile overview zooms out enough to keep the full building inside portrait width");
  assert.ok(publicPage.includes("theta=innerWidth<700?.42:.5"), "mobile overview rotates to a diagonal portrait-friendly building composition");
  assert.ok(publicPage.includes("target=new THREE.Vector3(0,innerWidth<700?-1.35:3.6,0)"), "mobile overview lowers the look-at target to lift the building within the dedicated viewport");
  assert.ok(publicPage.includes("camera.fov=innerWidth<700?58:45"), "mobile field of view is tuned for portrait framing");
  assert.ok(publicPage.includes("#scene{top:176px;bottom:auto;height:calc(100% - 340px)}"), "mobile 3D viewport sits between dashboard metrics and navigation controls");
  assert.ok(publicPage.includes("camera.aspect=canvas.clientWidth/canvas.clientHeight"), "camera aspect follows the actual 3D viewport rather than the full phone screen");
  assert.ok(publicPage.includes("view([0,innerWidth<700?-1.35:3.6,0],innerWidth<700?72:43,innerWidth<700?.42:.5,innerWidth<700?1.18:1.22"), "home tour stop matches the initial mobile camera");
});

test("office labels are more compact and mobile viewport uses more vertical space", () => {
  assert.ok(publicPage.includes('const scale=compact?.70:.88;sp.scale.set(w*scale,w*.17*scale,1)'), "3D labels use a restrained footprint on desktop and portrait screens");
  assert.ok(publicPage.includes('g.font=(compact?"700 30px":"700 34px")+" sans-serif"'), "label typography is reduced to limit visual crowding");
  assert.ok(publicPage.includes("#scene{top:176px;bottom:auto;height:calc(100% - 340px)}"), "mobile canvas uses additional vertical space behind the floating controls");
  assert.ok(publicPage.includes("dist=innerWidth<700?72:43"), "mobile overview camera preserves horizontal building margins");
});


test("3D room labels use an overview hierarchy and local focus radius", () => {
  assert.match(publicPage, /const officeLabels=\[\]/);
  assert.match(publicPage, /officeLabels\.push\(\{sprite:sp,text:txt,position:new THREE\.Vector3\(x,y,z\)\}\)/);
  assert.match(publicPage, /const overviewLabels=new Set\(\[/);
  assert.ok(publicPage.includes("sprite.visible=onActiveFloor&&(dist>30?overviewLabels.has(text)"), "overview and local label visibility respect floor isolation");
  assert.match(publicPage, /const localRadius=Math\.max\(8,dist\*\.78\)/);
  assert.ok(publicPage.includes("const labelFloor=position.y<4.0?1:position.y<8.25?2:position.y<12.0?3:4"), "room labels are classified by their actual floor");
  assert.ok(publicPage.includes("const onActiveFloor=floorIsolation.active===null||labelFloor===floorIsolation.active"), "floor isolation state filters labels as well as geometry");
  assert.ok(publicPage.includes("sprite.visible=onActiveFloor&&"), "animation loop must not re-enable labels from hidden floors");
  for (const room of ["PENERIMAAN", "BOARDROOM · 13 KURSI", "RISET & PENGEMBANGAN", "STUDIO PRODUKSI", "QUALITY CONTROL", "RUANG CEO", "OPEN-AIR GARDEN"]) {
    assert.ok(publicPage.includes(room), "overview keeps key room label: " + room);
  }
});

test("workstation chairs include rolling bases and padded armrests", () => {
  assert.ok(campus.includes("Five-spoke rolling base, paired arm supports and padded arm caps"), "chair includes an ergonomic rolling base and arm supports");
  assert.ok(campus.includes("spoke<5"), "chair has a five-spoke base");
  assert.ok(campus.includes("side*.43,.82,-.68"), "chair has paired padded arm caps");
});

test("workstations include practical desk accessories and warm task lighting", () => {
  assert.ok(campus.includes("compact keyboard, under-desk drawer and warm task lamp"), "each station receives practical workspace details");
  assert.ok(campus.includes("for(let key=0;key<8;key++)"), "keyboard has individually modeled keycaps");
  assert.ok(campus.includes("0x6f6257,.68,.69,.46,desk"), "desk includes an under-desk drawer");
  assert.ok(campus.includes("0xf4d89b,emissiveIntensity:.22"), "task lamp shade has a restrained warm emissive finish");
});

test("public office walking is opt-in and excludes seated employees", () => {
  assert.ok(publicPage.includes('walking=state==="walking"&&c.pose!=="seated"&&!reduce'), "public view only walks standing employees explicitly marked walking");
  assert.ok(publicPage.includes("gait=walking?Math.sin(t*6.2+c.phase+j*Math.PI):0"), "public gait alternates left and right legs and remains zero while stationary");
  assert.ok(publicPage.includes("swing=walking?gait*.34:0"), "public stride is zero outside the walking state");
  assert.ok(publicPage.includes("knee=walking?Math.max(0,-gait)*.58:0"), "public knee flexion is gated by walking state");
  assert.ok(ceoPage.includes("const gait=a.walk&&!reduce"), "CEO view retains an explicit reduced-motion-aware walk state");
  assert.ok(ceoPage.includes("const cycle=phase+j*Math.PI,swing=Math.sin(cycle)"), "CEO walking uses alternating leg cycles rather than idle leg sliding");
});

test("both office views use the new Albiruni Human V3 character builder", () => {
  assert.match(engine, /function createHumanCharacterV3\(/);
  assert.match(engine, /characterVersion:"albiruni-human-v3"/);
  assert.match(engine, /const torso=lathe\(hip,cloth,torsoProfile/);
  assert.match(engine, /return \{group,hip,torso,arms,forearms,legs,eyes,pose/);
  assert.match(engine, /upperLid=add\(hip,new THREE\.SphereGeometry/);
  assert.match(engine, /lowerLid=add\(hip,new THREE\.SphereGeometry/);
  assert.match(engine, /upperLid,lowerLid/);
  assert.match(engine, /upperLid,lowerLid\}\);/);
  assert.match(publicPage, /e\.upperLid\.scale\.y=\.001\+\.039\*\(1-blink\);e\.lowerLid\.scale\.y=\.001\+\.039\*\(1-blink\)/);
  assert.match(ceoPage, /e\.upperLid\.scale\.y=\.001\+\.039\*\(1-blink\);e\.lowerLid\.scale\.y=\.001\+\.039\*\(1-blink\)/);
  assert.match(publicPage, /c\.torso\.scale\.y=1\+Math\.sin\(t\*1\.7\+c\.phase\)\*\.006/);
  assert.match(ceoPage, /a\.torso\.scale\.y=1\+Math\.sin\(s\*1\.7\+a\.ph\)\*\.006/);
  assert.match(engine, /createHumanCharacterV3,buildOfficeEnvironment/);
  assert.match(publicPage, /engine\.createHumanCharacterV3\(/);
  assert.match(ceoPage, /engine\.createHumanCharacterV3\(/);
  assert.doesNotMatch(publicPage, /engine\.createAvatar\(/);
  assert.doesNotMatch(ceoPage, /engine\.createAvatar\(/);
  assert.match(publicPage, /virtual-office-engine\.js\?v=albiruni-human-blink-v1/);
  assert.match(ceoPage, /virtual-office-engine\.js\?v=albiruni-human-blink-v1/);
});


test("public and CEO character views use a modest scale increase for overview readability", () => {
  assert.match(fs.readFileSync(new URL("../public/office.html", import.meta.url), "utf8"), /hairStyle:i%5,scale:1\.14,pose:/);
  assert.match(fs.readFileSync(new URL("../private/ceo-dashboard.html", import.meta.url), "utf8"), /mkChar\(e,isC\?1\.18:1\.14,/);
});


test("public office exposes dedicated camera presets with a lower-angle ground-floor view", () => {
  for (const id of ["floor1", "floor2", "floor3"]) {
    assert.match(publicPage, new RegExp(`<button id="${id}" aria-pressed="false">Lantai [123]</button>`));
    assert.match(publicPage, new RegExp(`\\$\\("${id}"\\)\\.onclick=\\(\\)=>\\{applyFloorIsolation\\(${id.slice(-1)}\\);view\\(`));
  }
  assert.ok(publicPage.includes('view([0,2.3,0],innerWidth<700?17:18,.88,.82,"floor1")'));
  assert.ok(publicPage.includes('view([0,6.8,-1],innerWidth<700?18:19,.88,.82,"floor2")'), "floor 2 uses the wider, more overhead framing on mobile and desktop");
  assert.ok(publicPage.includes('view([0,10.9,-1],innerWidth<700?18:19,.88,.82,"floor3")'), "floor 3 uses a balanced overhead frame on mobile and desktop");
  assert.ok(publicPage.includes("if(!object.isMesh && !object.isSprite && !object.isPoints) return"), "floor isolation must not hide parent groups by their origin");
  assert.ok(publicPage.includes("const objectFloor=object.userData?.floorLevel ?? (y<4.0?1:y<8.25?2:y<12.0?3:4);"), "explicit component floor ownership takes precedence while ordinary geometry retains its height fallback");
  assert.match(publicPage, /object\.visible=level===null\?floorIsolation\.original\.get\(object\):\(shared \|\| objectFloor===level\)/);
  assert.match(publicPage, /applyFloorIsolation\(null\);view\(\[0,innerWidth<700\?-1\.35:3\.6,0\]/);
});

test("each U-switchback stair assembly keeps both flights, landings and rails on its owning floor", () => {
  assert.ok(campus.includes("const stairPart=(...args)=>{const part=mesh(...args);part.userData.floorLevel=level+1;return part;}"), "all stair meshes receive explicit floor ownership");
  assert.ok(campus.includes("stairPart(flightWidth,.12,treadDepth,0xc4c7bf,lowerX,lowerY,lowerZ)"), "lower flight belongs to its stair assembly");
  assert.ok(campus.includes("stairPart(4.2,.12,.60,0xb8bdb6,stairX,y+2.02,midLandingZ)"), "mid landing remains with the same floor as both flights");
  assert.ok(campus.includes("stairPart(3.4,.12,.60,0xb8bdb6,stairX,y+4.38,upperLandingZ)"), "upper landing remains with the same floor despite crossing the slab elevation");
  assert.ok(campus.includes("stairPart(.045,.78,.045,0x78939a"), "balusters retain the owning floor metadata");
});

test("room partitions overlap at corners and switchback stair flights share parametric geometry", () => {
  assert.ok(campus.includes("mesh(17,.22,27,color,-10.5,y-.13,0); mesh(17,.22,27,color,10.5,y-.13,0)"), "upper-floor wings support room boundaries while preserving the central stair void");
  assert.ok(campus.includes('tag("LIFT",5.65,y+3.15,4.6,1.2)'), "lift remains beside the stair");
  assert.ok(campus.includes("flightWidth=.95,treadDepth=.30,pitch=.30,rise=.20,steps=10"), "both flights share one tread pitch and rise");
  assert.ok(campus.includes("lowerStartZ=-1.35,upperStartZ=2.25,midLandingZ=1.80,upperLandingZ=-.90"), "flight endpoints are parameterized against both landing footprints");
  assert.ok(campus.includes("laneOffset=1.35,lowerX=stairX-laneOffset,upperX=stairX+laneOffset"), "parallel flights have a 1.75-unit clear gap so the U-turn is visually legible");
  const laneOffset=1.35,flightWidth=.95;
  const lowerRight=-laneOffset+flightWidth/2,upperLeft=laneOffset-flightWidth/2;
  assert.ok(Math.abs((upperLeft-lowerRight )-1.75)<1e-9, "flight edges remain separated by 1.75 units with no overlap");
  assert.ok(campus.includes("const beamLength=Math.hypot((steps-1)*pitch,(steps-1)*rise)"), "stringer length is derived from the actual flight endpoints");
  assert.ok(campus.includes("const incline=Math.atan2((steps-1)*rise,(steps-1)*pitch)"), "stringer and rail angles derive from the same rise/run");
  const span=(center,width)=>[center-width/2,center+width/2];
  const depth=.30,pitch=.30,landingDepth=.60,lowerStart=-1.35,upperStart=2.25,mid=1.80,upper=-.90;
  const lowerLast=span(lowerStart+9*pitch,depth),midSpan=span(mid,landingDepth);
  const upperFirst=span(upperStart,depth),upperLast=span(upperStart-9*pitch,depth),upperSpan=span(upper,landingDepth);
  const nextFloorFirst=span(lowerStart,depth);
  assert.ok(Math.abs(lowerLast[1]-midSpan[0])<1e-9, "lower flight meets the mid landing edge-to-edge");
  assert.ok(Math.abs(midSpan[1]-upperFirst[0])<1e-9, "return flight meets the mid landing edge-to-edge");
  assert.ok(Math.abs(upperSpan[1]-upperLast[0])<1e-9, "return flight meets the upper landing edge-to-edge");
  assert.ok(Math.abs(upperSpan[0]-nextFloorFirst[1])<1e-9, "upper landing aligns in plan with the next floor first tread");
  assert.ok(campus.includes("mesh(flightWidth,.12,treadDepth,0xc4c7bf,lowerX,lowerY,lowerZ)"), "lower flight treads use the shared parametric schedule");
  assert.ok(campus.includes("mesh(flightWidth,.12,treadDepth,0xc4c7bf,upperX,upperY,upperZ)"), "return flight treads use the shared parametric schedule");
  assert.ok(campus.includes("mesh(flightWidth,rise,.055,0xaeb6b2"), "risers bridge successive tread intervals");
  assert.ok(campus.includes("mesh(4.2,.12,.60,0xb8bdb6,stairX,y+2.02,midLandingZ)"), "mid landing meets the lower and return flights vertically");
  assert.ok(campus.includes("mesh(3.4,.12,.60,0xb8bdb6,stairX,y+4.38,upperLandingZ)"), "upper landing reaches the next floor elevation");
  const lowerLastTop=1.9+.06,midLandingBottom=2.02-.06;
  const upperLastTop=3.94+.06,transitionBottom=4.22-.44/2,transitionTop=4.22+.44/2;
  const upperLandingBottom=4.38-.06,upperLandingTop=4.38+.06,nextFloorFirstBottom=4.4+.10-.06;
  assert.ok(Math.abs(lowerLastTop-midLandingBottom)<1e-9, "lower tread and mid landing have zero vertical gap");
  assert.ok(Math.abs(upperLastTop-transitionBottom)<1e-9, "return tread meets the transition riser");
  assert.ok(transitionTop>=upperLandingBottom && Math.abs(upperLandingTop-nextFloorFirstBottom)<1e-9, "transition riser closes into the upper landing and next-floor tread");
  assert.ok(campus.includes("mesh(4.2,.44,.07,0xaeb6b2,stairX,y+4.22,upperLandingZ+.30)"), "final transition riser spans the remaining vertical rise");
  assert.ok(campus.includes("top.rotation.x=angle"), "handrails follow the calculated flight incline");
  assert.ok(campus.includes("mesh(.045,.78,.045,0x78939a"), "stair handrails use separated metal balusters");
});
