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
  assert.ok(publicPage.includes('view([0,1.7,0],innerWidth<700?18:19,.42,1.05,"floor1")'));
  assert.ok(publicPage.includes('view([0,6.2,-1],innerWidth<700?19:22,.42,1.0,"floor2")'), "floor 2 uses the wider, more overhead framing on mobile and desktop");
  assert.ok(publicPage.includes('view([0,10.6,-1],innerWidth<700?20:22,.42,1.08,"floor3")'), "floor 3 uses a balanced overhead frame on mobile and desktop");
  assert.ok(publicPage.includes("if(!object.isMesh && !object.isSprite && !object.isPoints) return"), "floor isolation must not hide parent groups by their origin");
  assert.ok(publicPage.includes("const objectFloor=y<4.0?1:y<8.25?2:y<12.0?3:4;"), "inter-floor slabs must belong to the upper floor, not obscure the lower-floor cutaway");
  assert.match(publicPage, /object\.visible=level===null\?floorIsolation\.original\.get\(object\):\(shared \|\| objectFloor===level\)/);
  assert.match(publicPage, /applyFloorIsolation\(null\);view\(\[0,innerWidth<700\?-1\.35:3\.6,0\]/);
});

test("room partitions overlap at corners and stair uses a complete switchback flight", () => {
  assert.ok(campus.includes("mesh(17,.22,27,color,-10.5,y-.13,0); mesh(17,.22,27,color,10.5,y-.13,0)"), "upper-floor wings extend inward to reduce the oversized atrium void while supporting room boundaries");
  assert.ok(campus.includes("side*1.95,y+.55,0"), "atrium guardrails align with the actual upper-floor slab edges");
  assert.ok(campus.includes("const cornerLap=.12,len=rawLen+cornerLap"), "partition ends overlap at perpendicular wall junctions");
  assert.ok(campus.includes("const baseH=.92,upperH=height-baseH,post=.10"), "room partitions use a solid lower panel with clear upper glazing");
  assert.ok(campus.includes("glass(Math.max(.1,span-.06),upperH-.08,.045"), "upper glazing spans each wall segment without leaving accidental gaps");
  assert.ok(campus.includes("mesh(span,.10,.16,frame,cx,y+height-.05,cz)"), "partition segments have a continuous top rail");
  assert.ok(campus.includes("wallPiece(side,midX-(gap+side)/2,z1)"), "horizontal partition door segments retain their original wall axis");
  assert.ok(campus.includes("wallPiece(side,x1,midZ-(gap+side)/2)"), "vertical partition door segments retain their original wall axis");
  assert.ok(campus.includes("wallPiece(side,x1,midZ+(gap+side)/2)"), "vertical partition second jamb remains aligned");
  assert.ok(campus.includes('tag("LIFT",5.65,y+3.15,4.6,1.2)'), "lift is relocated into the circulation spine beside the stair");
  assert.ok(campus.includes("const y=levels[level],stairX=0,stairZ=0,flightWidth=1.28,tread=.30,treadDepth=.26,rise=.20,flightSteps=11"), "stair geometry is dimensioned as two consistent flights");
  assert.ok(campus.includes("stairX=0,stairZ=0"), "stairwell is centered within the 4-by-7-unit atrium void and kept clear of adjacent room footprints");
  assert.ok(campus.includes("partition(3,2,17,2,y2,2.8,1.6)"), "CEO suite perimeter closes at the atrium-facing side with a dedicated doorway");
  assert.ok(campus.includes("const lowerY=y+.10+i*rise,lowerZ=stairZ-1.5+i*tread;"), "first stair flight computes its ascending tread positions");
  assert.ok(campus.includes("mesh(flightWidth,.16,treadDepth,0xc4c7bf,stairX-.78,lowerY,lowerZ);"), "first stair flight places each tread on the ascending path");
  assert.ok(campus.includes("const upperY=y+2.30+i*rise,upperZ=stairZ+1.5-i*tread;"), "return flight computes its ascending tread positions");
  assert.ok(campus.includes("mesh(flightWidth,.16,treadDepth,0xc4c7bf,stairX+.78,upperY,upperZ);"), "return flight also uses non-overlapping tread geometry");
  assert.ok(campus.includes("Closed risers prevent the stair from reading as a stack of floating slabs"), "each stair flight has closed riser faces");
  assert.ok(campus.includes("mesh(flightWidth,rise,.07,0xaeb6b2"), "stair risers bridge the vertical step intervals");
  assert.ok(campus.includes("Steel stringers carry both flights and visually connect the landings"), "both stair flights have structural stringers");
  assert.ok(campus.includes("beam.rotation.x=-.588") && campus.includes("beam.rotation.x=.588"), "stair stringers follow opposing flight slopes");
  assert.ok(campus.includes("mesh(4.2,.16,1.05,0xb8bdb6,stairX,y+2.22,stairZ+1.5)"), "stair includes a mid-landing");
  assert.ok(campus.includes("mesh(4.0,.22,.22,0x71868a,stairX,y+2.04,stairZ+1.5)"), "intermediate landing is structurally tied across the atrium slab edges");
  assert.ok(campus.includes("mesh(4.2,.16,1.05,0xb8bdb6,stairX,y+4.32,stairZ-1.5)"), "stair includes an upper landing");
  assert.ok(campus.includes("top.rotation.x=angle"), "handrails follow the incline of each stair flight");
  assert.ok(campus.includes("for(const x of [stairX-1.38,stairX-.18])rail(x,y+1.92,stairZ,-.588)"), "first flight has slim open handrails on both sides");
  assert.ok(campus.includes("for(const x of [stairX+.18,stairX+1.38])rail(x,y+4.12,stairZ,.588)"), "return flight has matching sloped handrails");
  assert.ok(campus.includes("mesh(.045,.72,.045,0x78939a"), "stair handrails use spaced metal balusters instead of solid wall panels");
});
