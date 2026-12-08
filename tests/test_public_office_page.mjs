import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import vm from "node:vm";

const html = fs.readFileSync(new URL("../public/office.html", import.meta.url), "utf8");
const engine = fs.readFileSync(new URL("../public/js/virtual-office-engine.js", import.meta.url), "utf8");
const publicOfficeApi = fs.readFileSync(new URL("../api/public-office.mjs", import.meta.url), "utf8");
const naturalFinish = fs.readFileSync(new URL("../public/js/modern-natural-finish.js", import.meta.url), "utf8");

test("modern-natural executive refresh adds distinct CEO and coordination finishes without moving operational logic", () => {
  for (const marker of ["CEO private office: warm timber feature wall", "Management coordination room: its own identity", "Shared operational suites: matching desk-zone rugs", "Small architectural accents make circulation feel intentional", "executiveRug", "suiteRug", "coveGlow"]) {
    assert.ok(naturalFinish.includes(marker), "missing refined interior detail: " + marker);
  }
});

test("studio suite contains lightweight camera, podcast microphone, softbox and acoustic treatment", () => {
  for (const feature of ["Studio Visual & Audio: compact production equipment", "Acoustic treatment", "Camera tripod", "Podcast microphone", "Softbox on a narrow stand"]) {
    assert.ok(naturalFinish.includes(feature), "missing studio feature: " + feature);
  }
  assert.ok(naturalFinish.includes("studioFloor=6"));
  assert.ok(naturalFinish.includes("emissive:0xffd9a0,emissiveIntensity:.42"), "softbox diffuser emits warm light");
});

test("public office uses the shared interactive Three.js 3D engine", () => {
  assert.ok(html.includes('/vendor/three-r128.min.js'));
  assert.equal(html.includes("cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"), false);
  assert.ok(html.includes("createVirtualOfficeEngine"));
  assert.ok(html.includes("virtual-office-engine.js"));
  for (const room of ["MUSHOLLA", "RUANG RAPAT UTAMA", "RUANG SERVER", "KAFE & PANTRY KARYAWAN", "AREA WUDHU", "TOILET & SANITASI · LANTAI 1", "TOILET & SANITASI · LANTAI 2", "TOILET & SANITASI · LANTAI 3", "GUDANG & HOUSEKEEPING", "RUANG RAPAT DIREKSI", "LOUNGE EKSEKUTIF", "SEKRETARIAT DIREKSI", "Kolam Renang Rooftop", "Taman Bunga & Lounge", "Kantor CEO"]) assert.ok(engine.includes(room));
  for (const marker of ["Kantor CEO", "Riset & Editorial", "Studio Visual & Audio", "Quality & Lisensi", "Editing & Arsip", "Publikasi & Analitik", "const suites=", "glassPartition"]) assert.ok(engine.includes(marker), "department suite geometry includes " + marker);
  for (const obsolete of ["Riset & Pengembangan", "Studio Produksi", "Quality Control", "const wayfinding="]) assert.equal(engine.includes(obsolete), false, "obsolete room labels are removed");
  assert.ok(html.includes('view([-15.5,13.3,-14.5],13'));
  assert.ok(html.includes('view([-15.5,7.3,-5.5],12'));
  assert.ok(html.includes('view([10.5,7.3,3.5],12'));
  assert.ok(html.includes('view([0,1.35,15.7],11'));
  assert.ok(html.includes('["lobby","Lobi"]'));
  assert.ok(html.includes("Seret untuk memutar"));
});

test("modern-natural finish aligns department lighting, ceiling coves and studio equipment to the new room layout", () => {
  assert.ok(naturalFinish.includes("const departments="));
  assert.equal((naturalFinish.match(/accent:0x/g)||[]).length, 6, "all six suites receive distinct restrained accent colors");
  assert.ok(naturalFinish.includes("new THREE.BoxGeometry(1.7,.075,.48)"), "department ceiling light panels are present");
  assert.ok(naturalFinish.includes("floorY:12"), "CEO suite details are assigned to the third floor");
  assert.ok(naturalFinish.includes("floorY:6"), "operational suite details are assigned to the second floor");
  assert.ok(naturalFinish.includes("const floorY=room.floorY,ceilingLightY=floorY+2.72"), "ceiling lights follow each suite's storey height");
  assert.ok(naturalFinish.includes("floorY+.095"), "threshold accents sit on the matching floor slab");
  assert.ok(naturalFinish.includes("floorY+.58"), "corner planters are raised to the matching floor");
  assert.ok(naturalFinish.includes("room.x+innerSide*5.1"), "department threshold accents align with atrium-facing doors");
  assert.ok(naturalFinish.includes("const px=room.x+(room.x<0?-3.7:3.7)"), "planters stay in suite corners away from atrium-facing doors");
  assert.ok(naturalFinish.includes("Executive lounge furniture is already placed"), "duplicate legacy lounge furniture is not recreated");
  assert.ok(naturalFinish.includes("const coveGlow="), "department suites receive restrained indirect ceiling lighting");
  assert.ok(naturalFinish.includes("new THREE.BoxGeometry(4.65,.028,.045)"), "linear ceiling coves use lightweight emissive surfaces");
  assert.ok(naturalFinish.includes("const revealMetal="), "suite ceilings receive subtle architectural metal reveals");
});

test("rooftop flowers use instanced batches to limit draw calls", () => {
  assert.ok(engine.includes("function atriumFloor(y)"), "floor plates form a continuous central atrium void");
  assert.ok(engine.includes("atriumBalustrade(5.72);atriumBalustrade(11.72)"), "upper-floor atrium edges are protected");
  assert.ok(engine.includes("atriumBalustrade(roofY-.28)"), "open rooftop atrium has a protective balustrade");
  assert.ok(engine.includes("const roomWidth=10.8,roomDepth=8.8"), "department rooms have expanded, consistent proportions");
  assert.ok(engine.includes("atriumCanopy.position.set(0,3.35,0)"), "ground-floor atrium has a natural focal point");
  assert.ok(engine.includes("roofDeckMaterial"), "rooftop paving follows the open atrium footprint");
  assert.ok(engine.includes("new THREE.InstancedMesh(geometry,material,positions.length)"));
  assert.ok(engine.includes("flowerPositions=flowerColors.map(()=>[])"));
  assert.ok(engine.includes("petalTransforms.push"));
  assert.ok(engine.includes("batch.instanceMatrix.needsUpdate=true"));
  assert.equal(engine.includes("function flower(x,z,color,index)"), false, "individual flower meshes are not created");
});

test("public office exposes adaptive graphics quality controls without changing live activity data", () => {
  for (const marker of ['id="quality"', 'const graphicsProfiles=', 'name:"Otomatis"', 'name:"Tinggi"', 'name:"Seimbang"', 'name:"Hemat"', 'renderer.setPixelRatio', 'renderer.shadowMap.enabled=shadows', 'renderer.shadowMap.needsUpdate=true']) {
    assert.ok(html.includes(marker), "missing graphics quality control: " + marker);
  }
  assert.ok(html.includes('addEventListener("resize",applyGraphicsProfile)'), "graphics profile adapts when viewport changes");
  assert.ok(html.includes("const mobile=innerWidth<700"), "automatic and balanced presets adapt to mobile viewports");
  assert.ok(html.includes('fetch("/api/public-office",{cache:"no-store"})'), "live operational data source remains unchanged");
});

test("public office maps sanitized live activity to role-level 3D avatars", () => {
  assert.ok(html.includes('fetch("/api/public-office",{cache:"no-store"})'));
  assert.ok(html.includes("setInterval(()=>{if(!document.hidden)refresh()},10000)"));
  assert.ok(html.includes("roles.some(r=>r[0]===a.id)"));
  assert.ok(html.includes("indicator.material.color.setHex"));
});

test("public office keeps employee identities and private controls out of the public page", () => {
  for (const privateName of ["Fadli Mokodompit", "Baiq Nurhayati", "Cut Rahmi", "Daeng Rusdi"]) assert.equal(html.includes(privateName), false);
  for (const privateField of ["provider_usage", "api_key", "drive.google.com", "review_folder", "employee_email"]) assert.equal(html.includes(privateField), false);
  assert.equal(html.includes("Buka antrean Menunggu-Review"), false);
});

test("public office supports reduced motion and explicit freshness states", () => {
  for (const marker of ["prefers-reduced-motion:reduce", "data-state=stale", "DATA LAMA", "DATA BELUM TERSEDIA"]) assert.ok(html.includes(marker));
});

test("public inline renderer script parses after its module import is removed", () => {
  const start = html.indexOf('<script type="module">');
  const end = html.indexOf("</script>", start);
  assert.ok(start >= 0 && end > start, "inline module script exists");
  const source = html.slice(start + '<script type="module">'.length, end);
  const executable = source.split("\n").filter(line => !line.trimStart().startsWith("import ")).join("\n");
  assert.doesNotThrow(() => new vm.Script(executable));
});

test("CEO and public office load the same privacy-safe 3D engine module", async () => {
  const ceo = fs.readFileSync(new URL("../private/ceo-dashboard.html", import.meta.url), "utf8");
  for (const page of [ceo, html]) {
    assert.ok(page.includes("createVirtualOfficeEngine"));
    assert.ok(page.includes('/js/virtual-office-engine.js'));
  }
  assert.ok(engine.includes("export function createVirtualOfficeEngine"));
  assert.ok(engine.includes("function createAvatar"));
  assert.ok(engine.includes("function buildOfficeEnvironment"));
  assert.ok(engine.includes("function buildWorkstations"));
  assert.equal(engine.includes("\
"), false, "shared engine contains no escaped newline tokens");
  assert.ok(engine.includes("mobileViewport?1.35:1.65"), "mobile rendering is capped for balanced performance");
  assert.ok(engine.includes("const iris=material"), "procedural avatars include iris detail");
  assert.ok(engine.includes("curved strand highlights"), "procedural avatars include layered hair strand detail");
  assert.ok(engine.includes("skin microtexture"), "procedural avatars share a lightweight skin microtexture");
  assert.ok(engine.includes("bumpScale:.012"), "skin material includes subtle surface relief");
  assert.ok(engine.includes("return {group,hip,arms,forearms,legPivots,kneePivots,seated}"), "avatar returns articulated arms and optional walking leg pivots");
  assert.ok(html.includes("c.forearms.forEach"), "public activity animates the forearms");
  assert.ok(ceo.includes("forearms:a.forearms"), "CEO renderer receives the articulated forearms");
  assert.ok(engine.includes("Desktop tower, shallow drawer, mouse pad and mouse"), "workstations include additional equipment detail");
  assert.ok(engine.includes("new THREE.CanvasTexture(woodCanvas)"), "workstation desks use a shared lightweight wood-grain texture");
  assert.ok(engine.includes("Tiny webcam and restrained UI panels"), "workstation monitors include subtle hardware and display details");
  assert.ok(engine.includes("new THREE.CanvasTexture(display)"), "monitors render individual work interfaces");
  assert.ok(engine.includes("seated=false"), "avatar engine supports a seated desk posture");
  assert.ok(engine.includes("const thigh=cylinder"), "seated avatars bend their legs at the desk");
  assert.ok(ceo.includes("engine.buildOfficeEnvironment"));
  assert.ok(ceo.includes("engine.buildWorkstations"));
  assert.ok(html.includes("engine.buildOfficeEnvironment"));
  assert.ok(html.includes("engine.buildWorkstations"));
  for (const secret of ["Fadli Mokodompit", "Baiq Nurhayati", "caca.sopandi@gmail.com", "api_key", "provider_usage"]) assert.equal(engine.includes(secret), false);
  await import("data:text/javascript;base64," + Buffer.from(engine).toString("base64"));
  for (const page of [ceo, html]) {
    const start = page.indexOf('<script type="module">');
    const end = page.indexOf("</script>", start);
    assert.ok(start >= 0 && end > start, "module script exists");
    const source = page.slice(start + '<script type="module">'.length, end);
    const executable = source.split("\n").filter(line => !line.trimStart().startsWith("import ")).join("
");
    assert.doesNotThrow(() => new vm.Script(executable));
  }
});

test("public office provides accessible immersive room navigation", () => {
  for (const id of ["home", "director", "editorial", "visual", "qc", "archive", "publisherRoom", "lobby", "meeting", "prayer", "garden", "server", "cafe"]) {
    assert.ok(html.includes('id="' + id + '"'));
  }
  assert.ok(html.includes('aria-label="Navigasi ruang kantor"'));
  assert.ok(html.includes('aria-pressed="false"'));
  assert.ok(html.includes('function angleDelta(from,to)'));
  assert.ok(html.includes("camGoal={target:new THREE.Vector3(...t),dist:d,theta:th,phi:ph}"));
  assert.ok(html.includes("function focusRole(index)"));
  assert.ok(html.includes('button[data-role]'));
  assert.ok(html.includes("angleDelta(theta,camGoal.theta)"));
});

test("public office room navigation respects reduced-motion preferences", () => {
  assert.ok(html.includes('reduce?1:Math.min(1,dt*4)'));
  assert.ok(html.includes('matchMedia("(prefers-reduced-motion:reduce)")'));
});

test("public office pauses its render loop while the tab is hidden", () => {
  assert.ok(html.includes("function startRender()"));
  assert.ok(html.includes("function stopRender()"));
  assert.ok(html.includes("cancelAnimationFrame(animationFrame)"));
  assert.ok(html.includes('document.addEventListener("visibilitychange"'));
  assert.ok(html.includes('if(document.hidden){stopRender();stopTour("Tur dijeda · tab tidak aktif")}else{startRender();refresh()}'));
});

test("public office keeps role focus controls stable across telemetry refreshes", () => {
  assert.ok(html.includes("function renderActivityControls()"));
  assert.ok(html.includes("if(!root.children.length)"));
  assert.ok(html.includes("roles.forEach(([id])=>{const b=root.querySelector"));
  assert.ok(html.includes("renderActivityControls();"));
});

test("public office allows manual orbit and zoom to interrupt camera transitions", () => {
  assert.ok(html.includes('role="group" aria-live="polite"'));
  assert.ok(html.includes('pointerdown",e=>{stopTour("Tur dihentikan · kamera manual");camGoal=null;'));
  assert.ok(html.includes('wheel",e=>{e.preventDefault();stopTour("Tur dihentikan · zoom manual");camGoal=null;'));
});


test("walking avatars have articulated upper-leg and knee pivots while seated avatars remain static", () => {
  assert.ok(engine.includes("const legPivots=[],kneePivots=[]"));
  assert.ok(engine.includes("legPivots.push(upper);kneePivots.push(lower)"));
  assert.ok(engine.includes("return {group,hip,arms,forearms,legPivots,kneePivots,seated}"));
  assert.ok(html.includes("seated:true"), "the 12 workstation employees keep seated posture");
  assert.ok(html.includes("seated:false"), "walking staff use the articulated standing rig");
});

test("public office animates two staff along separate ground-floor routes with alternating planted steps", () => {
  assert.ok(html.includes("const walkingChars=["));
  assert.ok(html.includes("createWalker(0,[[-22.4,20.5],[-22.4,-20.5],[22.4,-20.5],[22.4,20.5]])"));
  assert.ok(html.includes("createWalker(1,[[22.4,20.5],[22.4,-20.5],[-22.4,-20.5],[-22.4,20.5]])"));
  assert.ok(html.includes("Koridor perimeter menghindari ruang privat, musholla, dan ruang server"));
  assert.ok(html.includes("[[-22.4,20.5],[-22.4,-20.5],[22.4,-20.5],[22.4,20.5]]"), "west walker follows the outer circulation loop");
  assert.ok(html.includes("[[22.4,20.5],[22.4,-20.5],[-22.4,-20.5],[-22.4,20.5]]"), "east walker follows the outer circulation loop");
  assert.ok(engine.includes("const pathMat="), "ground floor includes a continuous perimeter circulation loop");
  assert.ok(engine.includes("Main entrance: a clear double-glass door and weather canopy"), "main entry connects the exterior to reception");
  assert.ok(engine.includes("box(46,.025,2.2,pathMat,0,.085,20.5)"), "south circulation route remains clear of the reception interior");
  assert.ok(engine.includes("box(2.4,.025,41,pathMat,-22.4,.085,0)"), "side corridors connect both ends of the perimeter loop");
  assert.ok(engine.includes("RUANG RAPAT DIREKSI"), "executive floor includes a dedicated boardroom");
  assert.ok(engine.includes('MUSHOLLA",x:-15,z:-9,w:10.8,d:12'), "musholla stays clear of the west perimeter walkway");
  assert.ok(engine.includes('MUSHOLLA",x:-15,z:-9,w:10.8,d:12,doorSide:"east",doorWidth:1.5'), "musholla door faces the wudhu room");
  assert.ok(engine.includes('AREA WUDHU",x:-7.3,z:-9,w:4.5,d:8,doorSide:"west",doorWidth:1.5'), "wudhu door is directly beside musholla door");
  assert.equal(engine.includes("[-18,-10]"), false, "tree is removed from the center of the musholla");
  assert.ok(engine.includes('RUANG KOORDINASI MANAJEMEN",x:-15.5,z:-14.5,w:8,d:8,y:12'), "management staff have a separate room outside CEO office");
  assert.ok(engine.includes("[-17.3,-15.4,0,12]"), "management workstation is moved into the separate coordination room");
  assert.ok(engine.includes("[-4.2,-14.5,0,12]"), "CEO workstation is inside the relocated CEO suite");
  assert.ok(engine.includes('{name:"Kantor CEO",x:-2.5,z:-14.5'), "CEO office occupies the dedicated executive position");
  assert.ok(engine.includes('{name:"Quality & Lisensi",x:12.5,z:-14.5'), "Quality suite is shifted away from the lift shaft");
  assert.ok(html.includes('view([12.5,7.3,-14.5],12'), "Quality camera is centered on its relocated room");
  for (const id of ["boardroom", "execLounge"]) assert.ok(html.includes('id="'+id+'"'), "executive rooms have camera navigation");
  assert.equal(html.includes('id="collab"'), false, "obsolete collaboration hub navigation is removed");
  assert.equal(html.includes('id="printHub"'), false, "obsolete print hub navigation is removed");
  assert.ok(engine.includes('const innerSide=r.x<0?1:-1'), "department suite doors face the atrium");
  assert.ok(engine.includes('const suiteDoor=new THREE.Mesh'), "department suites have visible glass access doors");
  assert.ok(engine.includes('const frontPane=new THREE.Mesh'), "obsolete front openings are closed with glass partitions");
  assert.ok(engine.includes('const rearPane=new THREE.Mesh'), "rear suite walls are enclosed with glass partitions");
  assert.ok(engine.includes('const outerPane=new THREE.Mesh'), "outer suite walls remain enclosed");
  assert.ok(engine.includes('x:-15.5'), "suite geometry is grouped into compact wings");
  assert.ok(engine.includes('{name:"Publikasi & Analitik",x:10.5,z:3.5,color:0xd8cbb7,code:"06",floorY:6}'), "Publikasi suite is shifted west to create a clear stair approach");
  assert.ok(engine.includes('roomShell({name:"SEKRETARIAT DIREKSI",x:6,z:15,w:12,d:8,y:12'), "executive secretariat is moved away from the stairwell void");
  assert.ok(engine.includes('TOILET & SANITASI · LANTAI 2",x:-14,z:15,w:8,d:5,y:6'), "floor two has dedicated toilet facilities");
  assert.ok(engine.includes('TOILET & SANITASI · LANTAI 3",x:-14,z:15,w:8,d:5,y:12'), "floor three has dedicated toilet facilities");
  assert.ok(engine.includes('[[r.z-2.75,3.3],[r.z+2.75,3.3]]'), "atrium-facing doors are centered in their partition walls");
  assert.equal(engine.includes("HUB KOLABORASI & HUDDLE"), false, "obsolete collaboration room geometry is removed");
  assert.equal(engine.includes("PUSAT CETAK & DOKUMEN"), false, "obsolete print room geometry is removed");
  assert.equal(engine.includes('box(4.4,1,.9,0x8d6e63,3.1,.5,8.9)'), false, "legacy cafe furniture is not duplicated");
  assert.ok(html.includes("Koridor timur mengikuti sirkulasi perimeter tanpa memotong ruang rapat"));
  assert.ok(html.includes("c.group.rotation.y=Math.atan2(to[0]-from[0],to[1]-from[1])"));
  assert.ok(html.includes("c.legPivots[0].rotation.x=stride*.42"));
  assert.ok(html.includes("c.legPivots[1].rotation.x=-stride*.42"));
  assert.ok(html.includes("c.kneePivots[0].rotation.x=Math.max(0,-stride)*.72"));
  assert.ok(html.includes("c.kneePivots[1].rotation.x=Math.max(0,stride)*.72"));
  assert.ok(html.includes("if(!reduce)walkingChars.forEach(c=>"));
});

test("public avatars use distinct restrained motion for actual activity states", () => {
  assert.ok(html.includes("const {group,hip,arms,forearms}=avatar"));
   assert.ok(html.includes("seated:true"), "public office employees use seated workstation posture");
   assert.ok(html.includes("a.rotation.z+=(tap-a.rotation.z)"), "upper arms show visible typing motion");
  assert.ok(html.includes('active=(state==="working"||state==="unknown")&&!reduce'));
  assert.ok(html.includes('state==="waiting"?.045'));
  assert.ok(html.includes('state==="error"?-.07'));
  assert.ok(html.includes('state==="idle"?Math.sin(t*.8+c.phase)*.012'));
  assert.ok(html.includes('state==="error"?.78+.22*Math.sin(t*5+c.phase)'));
  assert.ok(html.includes('state==="working"?.9+.1*Math.sin(t*3+c.phase)'));
  assert.ok(html.includes('c.indicator.scale.setScalar(1)'));
});

test("public avatar activity animation remains still for unknown state and reduced motion", () => {
  assert.ok(html.includes('known=state!=="unknown"'));
  assert.ok(html.includes('if(!reduce&&known)'));
  assert.ok(html.includes('c.group.position.y=c.baseY;c.indicator.material.opacity=1'), "unknown or reduced-motion states preserve each employee floor height");
  assert.ok(html.includes("baseY:p[3]||0"), "each seated employee stores the workstation floor elevation");
  assert.ok(html.includes("c.group.position.y=c.baseY+bob"), "activity bobbing is added to the employee floor elevation");
});

test("public workstations reflect only the received role activity state", () => {
  assert.ok(html.includes("SC:screens"));
  assert.ok(html.includes("const screen=screens[seat[i]]"));
  assert.ok(html.includes('screen.material.emissiveIntensity=state==="working"?1.05:state==="waiting"?.78:state==="error"?.55:.72'));
});

test("public workstation status mapping follows the same anonymous role-to-desk assignment", () => {
  assert.ok(html.includes("const seat=[0,1,2,3,4,5,6,7,8,9,10,11]"), "each role is assigned to its matching department workstation");
  assert.ok(html.includes('["ceo","CEO"]'), "the CEO workstation carries the correct role label");
  assert.ok(html.includes("const screen=screens[seat[i]]"));
  assert.ok(html.includes('screen.material.emissiveIntensity=state==="working"?1.05'));
});

test("workstations are regrouped into six suites with two employees per department", () => {
  assert.ok(engine.includes("const roomSeatPositions=[[-4.2,-14.5,0,12],[-17.3,-6.4,0,6],[-13.7,-6.4,0,6],[12.3,-15.4,0,6],[-17.3,2.6,0,6],[15.3,-15.4,0,6],[-13.7,2.6,0,6],[12.3,-6.4,0,6],[15.3,-6.4,0,6],[-17.3,-15.4,0,12],[8.7,2.6,0,6],[12.3,2.6,0,6]]"));
  assert.ok(html.includes("const seat=[0,1,2,3,4,5,6,7,8,9,10,11]"));
  assert.ok(engine.includes("Dua workstation per ruang"));
  assert.ok(engine.includes("koordinasi/CEO, riset/editorial, studio visual/audio"));
  assert.ok(engine.includes("quality/lisensi, editing/arsip, serta publikasi/analitik"));
  assert.ok(engine.includes("for(let i=0;i<12;i++)desk(WK[i][0],WK[i][1],WK[i][2],colors[i]??0x37474f,i===0,WK[i][3])"), "only the CEO workstation receives the larger executive desk");
  assert.ok(!engine.includes("desk(WK[11][0],WK[11][1],WK[11][2],colors[11]??0x1d3557,true"), "the analytics workstation must not inherit the oversized executive desk");
});

test("public office offers an accessible visitor-controlled camera tour", () => {
  for (const id of ["tour", "tourPrev", "tourToggle", "tourNext", "tourStatus"]) assert.ok(html.includes('id="' + id + '"'));
  assert.ok(html.includes('aria-label="Tur kamera kantor"'));
  assert.ok(html.includes('aria-live="polite"'));
  assert.ok(html.includes('const tourStops=[["home","Seluruh gedung"],["floor1","Lantai 1 · Publik & fasilitas"],["floor2","Lantai 2 · Operasional"],["floor3","Lantai 3 · Eksekutif & rapat direksi"]'));
  assert.ok(html.includes("function startTour()"));
  assert.ok(html.includes("function stopTour(message="));
  assert.ok(html.includes("function scheduleTour()"));
  assert.ok(html.includes("showTourStop(tourIndex+1)"));
});

test("manual camera and room navigation interrupt the guided tour", () => {
  assert.ok(html.includes('stopTour("Tur dihentikan · kamera manual")'));
  assert.ok(html.includes('stopTour("Tur dihentikan · zoom manual")'));
  assert.ok(html.includes('stopTour("Tur dihentikan · navigasi manual")'));
  assert.ok(html.includes('stopTour("Tur dihentikan · fokus peran")'));
});

test("guided tour pauses when the public office tab becomes hidden", () => {
  assert.ok(html.includes('stopTour("Tur dijeda · tab tidak aktif")'));
  assert.ok(html.includes('if(document.hidden){stopRender();stopTour('));
});

test("resuming a paused camera tour keeps the current room before advancing", () => {
  assert.ok(html.includes('if(tourIndex<0)showTourStop(0);else $("tourStatus").textContent=(tourIndex+1)+"/"+tourStops.length'));
  assert.ok(html.includes("scheduleTour()}"));
});

test("guided camera tour covers all published office navigation stops in order", () => {
  const expected = ["home", "floor1", "floor2", "floor3", "floor4", "director", "editorial", "visual", "qc", "archive", "publisherRoom", "boardroom", "execLounge", "lobby", "meeting", "prayer", "garden", "server", "cafe"];
  const match = html.match(/const tourStops=\[(.*?)\];let tourIndex/s);
  assert.ok(match, "tour stop list exists");
  for (const id of expected) assert.ok(match[1].includes('["' + id + '"'));
  assert.equal((match[1].match(/\["/g) || []).length, expected.length);
});

test("public office resets omitted roles to unknown on partial telemetry snapshots", () => {
  assert.ok(html.includes('activity=Object.fromEntries(roles.map(([id])=>[id,"unknown"]));
const freshness='));
  assert.ok(html.includes("renderActivityControls();"));
});

test("public office clears stale activity and summary when telemetry is unavailable", () => {
  assert.ok(html.includes("function markUnavailable()"));
  assert.ok(html.includes('["active","waiting","published","attention"].forEach(id=>$(id).textContent="—")'));
  assert.ok(html.includes('c.indicator.visible=false'));
  assert.ok(html.includes('screen.material.emissiveIntensity=.72'));
  assert.ok(html.includes('markUnavailable()'));
});
test("public office never animates or counts stale telemetry as current activity", () => {
  assert.ok(html.includes('if(freshness==="stale"||freshness==="unavailable"){markUnavailable();return;}'));
});


test("public office bundles its pinned Three.js runtime locally with its MIT license", () => {
  const three = fs.readFileSync(new URL("../public/vendor/three-r128.min.js", import.meta.url), "utf8");
  const license = fs.readFileSync(new URL("../public/vendor/THREE-LICENSE.txt", import.meta.url), "utf8");
  assert.ok(three.startsWith("/*"));
  assert.ok(three.includes("THREE.WebGLRenderer"));
  assert.ok(license.includes("The MIT License"));
  assert.ok(license.includes("Copyright © 2010-2021 three.js authors"));
});

test("public office reports missing Three.js and WebGL context loss instead of leaving a blank canvas", () => {
  assert.ok(html.includes('id="renderError"'));
  assert.ok(html.includes('role="alert"'));
  assert.ok(html.includes("if(!window.THREE)throw new Error"));
  assert.ok(html.includes('canvas.addEventListener("webglcontextlost"'));
  assert.ok(html.includes("showRenderError("));
});


test("public activity uses a short Vercel edge cache without enabling browser caching", () => {
  assert.ok(publicOfficeApi.includes('res.setHeader("Cache-Control", "no-store, max-age=0")'));
  assert.ok(publicOfficeApi.includes('res.setHeader("Vercel-CDN-Cache-Control", "public, s-maxage=5, stale-while-revalidate=5")'));
  assert.ok(publicOfficeApi.indexOf('res.setHeader("Vercel-CDN-Cache-Control"') > publicOfficeApi.indexOf("const payload = project(snapshot)"));
});

test("shared 3D engine can load and normalize licensed GLB/GLTF avatar assets", () => {
  assert.ok(engine.includes("async function loadAvatarModel"));
  assert.ok(engine.includes("loader.load(url,resolve,undefined,reject)"));
  assert.ok(engine.includes("new THREE.Box3().setFromObject(model)"));
  assert.ok(engine.includes("const scale=height/size.y"));
  assert.ok(engine.includes("node.castShadow=true;node.receiveShadow=true"));
  assert.ok(engine.includes("new THREE.AnimationMixer(model)"));
  assert.ok(engine.includes("loadAvatarModel"));
});


test("public office exposes three floor navigation controls and the CEO private floor", () => {
  for (const id of ["floor1", "floor2", "floor3"]) assert.ok(html.includes('id="' + id + '"'));
  assert.ok(html.includes('const tourStops=[["home","Seluruh gedung"],["floor1","Lantai 1 · Publik & fasilitas"],["floor2","Lantai 2 · Operasional"],["floor3","Lantai 3 · Eksekutif & rapat direksi"]'));
  assert.ok(html.includes('group.position.set(p[0],p[3]||0,p[1])'));
  assert.ok(engine.includes('floorY:6'));
  assert.ok(engine.includes('floorY:12'));
  assert.ok(engine.includes('atriumFloor(5.72);atriumFloor(11.72)'), "upper floors preserve the central atrium void");
  assert.ok(engine.includes('function atriumFloor(y)'), "floor slabs are segmented around the atrium");
  assert.ok(engine.includes('atriumBalustrade(5.72);atriumBalustrade(11.72)'), "upper-floor atrium edges have glass guardrails");
  assert.equal(engine.includes('box(52,.42,44,0xd7d8d0,0,5.72,0)'), false, "second floor is not sealed across the atrium");
  assert.equal(engine.includes('box(52,.42,44,0xd7d8d0,0,11.72,0)'), false, "third floor is not sealed across the atrium");
  assert.ok(engine.includes("box(44.2,.42,16.5,floorColor,-3.9,y,13.75)"), "north floor slab is cut back for the stairwell");
  assert.ok(engine.includes("const stairFlights=["), "stairs include all three floor-to-floor flights");
  assert.ok(engine.includes("stairZ0=16.2,stairZ1=9.06"), "stairwell is set beyond the second-floor department suite edge");
  assert.ok(engine.includes("{base:0,x:stairX[0]") && engine.includes("{base:6,x:stairX[1]") && engine.includes("{base:12,x:stairX[0]"), "stairs connect ground, second, third and rooftop levels");
  assert.ok(engine.includes("[[6,stairZ1],[12,stairZ0],[18,stairZ1]]"), "each storey has a correctly aligned landing");
  assert.ok(engine.includes("stairGuard(3.6,1.05,.08,20,18.72,16.9)"), "rooftop stairwell opening has protective guardrails");
  assert.ok(engine.includes("stairGuard(.08,1.05,8.8,18.2,y+.72,12)"), "stairwell edges are protected on every upper floor");
  assert.ok(engine.includes("[20,6.8,3.6,2.6],[20,19.45,3.6,5.1]"), "rooftop deck leaves the stairwell open to the sky");
  assert.ok(engine.includes("[[-21,5],[-1,17],[13,-16]]"), "rooftop tree is relocated outside the stairwell void");
  assert.equal(engine.includes("[[-21,5],[-1,17],[20,13]]"), false, "no tree remains inside the stairwell void");
  assert.ok(engine.includes('Tamu & Rekan Bisnis'));
  assert.ok(engine.includes('Ruang Kerja CEO'));
});

test("main meeting room has 13 seats and a large presentation display", () => {
  assert.ok(engine.includes('for(let i=0;i<6;i++){addChair'));
  assert.ok(engine.includes('addChair(13,1.05,0,Math.PI/2'));
  assert.ok(engine.includes('RUANG RAPAT UTAMA · 13 KURSI'));
  assert.ok(engine.includes('box(6.4,2.35,.14,0x1a2930,13,2.05,-1.82)'));
  assert.ok(html.includes('view([13,2.2,3],18'));
});


test("public office includes an open-air rooftop with pool, lush flower beds and floor access", () => {
  assert.ok(html.includes('id="floor4"'));
  assert.ok(html.includes('["floor4","Lantai 4 · Rooftop terbuka"]'));
  assert.ok(html.includes('view([0,19.4,0],66'));
  assert.ok(engine.includes('const roofY=18'));
  assert.ok(engine.includes('Kolam Renang Rooftop'));
  assert.ok(engine.includes('Taman Bunga & Lounge'));
  assert.ok(engine.includes('const flowerColors='));
  assert.ok(engine.includes('Railing kaca perimeter'));
  assert.ok(engine.includes('{base:12,x:stairX[0],start:stairZ0,dir:-1,landingZ:stairZ1}'));
  assert.ok(engine.includes('[1.2,7.2,13.2,19.2]'));
  assert.equal(engine.includes('box(52,.42,44,0xd7d8d0,0,23.72,0)'), false, "rooftop has no ceiling slab");
});
