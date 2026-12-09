import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import vm from "node:vm";

const html = fs.readFileSync(new URL("../public/office.html", import.meta.url), "utf8");
const engine = fs.readFileSync(new URL("../public/js/virtual-office-engine.js", import.meta.url), "utf8");
const officeLayout = fs.readFileSync(new URL("../public/js/modern-office-layout.js", import.meta.url), "utf8");
const publicOfficeApi = fs.readFileSync(new URL("../api/public-office.mjs", import.meta.url), "utf8");

test("public office uses the shared interactive Three.js 3D engine", () => {
  assert.ok(html.includes('/vendor/three-r128.min.js'));
  assert.equal(html.includes("cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"), false);
  assert.ok(html.includes("createVirtualOfficeEngine"));
  assert.ok(html.includes("buildModernOffice"));
  assert.ok(html.includes("/js/modern-office-layout.js?v=multi-floor-4"));
  assert.ok(html.includes("virtual-office-engine.js"));
  assert.ok(html.includes("/js/virtual-office-engine.js?v=modern-cartoon-3d-6"), "public office cache-busts the shared renderer module");
  for (const room of ["Musholla", "Ruang Rapat", "Ruang Server", "Kafe", "Taman Santai", "Ruang Kerja"]) assert.ok(engine.includes(room));
  for (const marker of ["Riset & Pengembangan", "Studio Produksi", "Quality Control", "Lobi & Resepsionis", "addGlassDoor(-4.4,2.05,4.25)", "addGlassDoor(2.8,.25,1.95)", "glassWall(2.8,2.2,5.6,2.2,[[.8,2.2]])", "addHorizontalGlassDoor(2.2,3.6,5.0)", "const lobbyFloor=", "const carpet=", "carpet(4.2,2.65,0xb9cbd2,-2,8.05)", "doorGlass", "const wayfinding=", "01", "02", "03"]) assert.ok(engine.includes(marker), "department suite geometry includes " + marker);
  assert.ok(html.includes('view([-11,5.5,-5],innerWidth<700?22:14'));
  assert.ok(html.includes('view([0,5.5,-5],innerWidth<700?22:14'));
  assert.ok(html.includes('view([11,5.5,-5],innerWidth<700?22:14'));
  assert.ok(html.includes('view([-11,1.5,6],11'));
  assert.ok(html.includes('["lobby","Lobi"]'));
  assert.ok(html.includes("Seret untuk memutar"));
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
    assert.ok(page.includes("/js/virtual-office-engine.js?v=modern-cartoon-3d-6"), "both office views load the current versioned renderer");
  }
  assert.ok(engine.includes("export function createVirtualOfficeEngine"));
  assert.ok(engine.includes("function createAvatar"));
  assert.ok(engine.includes("function buildOfficeEnvironment"));
  assert.ok(engine.includes("function buildWorkstations"));
  assert.equal(engine.includes("\\n"), false, "shared engine contains no escaped newline tokens");
  assert.ok(engine.includes("mobileViewport?1.35:1.65"), "mobile rendering is capped for balanced performance");
  assert.ok(engine.includes("const iris=material"), "procedural avatars include iris detail");
  assert.ok(engine.includes("curved strand highlights"), "procedural avatars include layered hair strand detail");
  assert.ok(engine.includes("skin microtexture"), "procedural avatars share a lightweight skin microtexture");
  assert.ok(engine.includes("bumpScale:.012"), "skin material includes subtle surface relief");
  assert.ok(engine.includes("modern-cartoon finish"), "shared office environment applies the modern-cartoon material finish");
  assert.ok(engine.includes("const styledMaterials=new Set()"), "shared materials are styled once to avoid cumulative color shifts");
  assert.ok(engine.includes("Math.min(.92,hsl.s*1.16+.035)"), "interior palette is gently more saturated without changing glass or textures");
  assert.ok(engine.includes("sphere(hip,skin,0,1.445,0,.355,.43,.325,40)"), "procedural employee heads use a friendly stylized proportion");
  assert.ok(engine.includes("sphere(hip,eyeWhite,x,1.475,.36,.074,.056,.034,20)"), "employee facial features remain readable at isometric viewing distance");
  assert.ok(engine.includes("return {group,hip,arms,forearms,legs,pose}"), "avatar includes articulated arms and legs");
  assert.ok(engine.includes("const seated=pose===\"seated\""), "avatars support seated working poses");
  assert.ok(engine.includes("hairStyle=0"), "avatar generator supports lightweight hairstyle variants");
  assert.ok(engine.includes("const hairVariant=((Math.trunc(hairStyle)%5)+5)%5"), "five hairstyle silhouettes are available");
  assert.ok(html.includes("skinTones=") && html.includes("hairTones="), "public team avatars use varied skin and hair palettes");
  assert.ok(html.includes("hairStyle:i%5"), "public team members receive distinct hairstyles");
  assert.ok(html.includes('c.pose==="seated"?-.68:-.04'), "seated employees keep hands positioned toward their desk while telemetry is unknown");
  assert.ok(html.includes('c.pose==="seated"?-.24:-.04'), "seated forearms remain in a natural typing pose");
  assert.ok(html.includes("c.forearms.forEach"), "public activity animates the forearms");
  assert.ok(ceo.includes("forearms:a.forearms"), "CEO renderer receives the articulated forearms");
  assert.ok(engine.includes("Desktop tower, shallow drawer, mouse pad and mouse"), "workstations include additional equipment detail");
  assert.ok(engine.includes("new THREE.CanvasTexture(woodCanvas)"), "workstation desks use a shared lightweight wood-grain texture");
  assert.ok(engine.includes("Tiny webcam and restrained UI panels"), "workstation monitors include subtle hardware and display details");
  assert.ok(ceo.includes("buildModernOffice"));
  assert.ok(ceo.includes("i%5"), "CEO dashboard employees use hairstyle variants");
  assert.ok(html.includes("buildModernOffice"));
  assert.ok(ceo.includes("modern-office-layout.js?v=multi-floor-4"));
  assert.ok(html.includes("modern-office-layout.js?v=multi-floor-4"));
  for (const secret of ["Fadli Mokodompit", "Baiq Nurhayati", "caca.sopandi@gmail.com", "api_key", "provider_usage"]) assert.equal(engine.includes(secret), false);
  await import("data:text/javascript;base64," + Buffer.from(engine).toString("base64"));
  for (const page of [ceo, html]) {
    const start = page.indexOf('<script type="module">');
    const end = page.indexOf("</script>", start);
    assert.ok(start >= 0 && end > start, "module script exists");
    const source = page.slice(start + '<script type="module">'.length, end);
    const executable = source.split("\n").filter(line => !line.trimStart().startsWith("import ")).join("\n");
    assert.doesNotThrow(() => new vm.Script(executable));
  }
});

test("public office provides accessible immersive room navigation", () => {
  for (const id of ["home", "lobby", "research", "production", "quality", "meeting", "prayer", "garden", "server", "cafe"]) {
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

test("public avatars use distinct restrained motion for actual activity states", () => {
  assert.ok(html.includes("const {group,hip,arms,forearms,legs}=avatar"));
  assert.ok(html.includes('state==="working"&&!reduce'));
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
  assert.ok(html.includes('c.group.position.y=c.baseY;c.indicator.material.opacity=1'));
});

test("public workstations reflect only the received role activity state", () => {
  assert.ok(html.includes("SC:screens"));
  assert.ok(html.includes("const screen=screens[seat[i]]"));
  assert.ok(html.includes('screen.material.color.setHex(state==="unknown"?0x37474f:statusColors[state])'));
});

test("public workstation mapping keeps each employee in the matching department or executive room", () => {
  assert.ok(html.includes("const seat=[10,0,3,7,4,8,5,6,2,11,9,1]"));
  assert.ok(html.includes("const screen=screens[seat[i]]"));
  assert.ok(html.includes('state==="unknown"?0x37474f:statusColors[state]'));
  assert.equal(html.includes("loadDistinctHuman("), false, "public employees must not be replaced by the uploaded legacy GLB models");
  assert.equal(html.includes("/assets/avatars/grab3d/"), false, "legacy GLB paths must not be used by the new procedural character set");
  assert.equal(html.includes("GLTFLoader-r128.js"), false, "public office does not need to load the legacy GLTF runtime");
});

test("public office offers an accessible visitor-controlled camera tour", () => {
  for (const id of ["tour", "tourPrev", "tourToggle", "tourNext", "tourStatus"]) assert.ok(html.includes('id="' + id + '"'));
  assert.ok(html.includes('aria-label="Tur kamera kantor"'));
  assert.ok(html.includes('aria-live="polite"'));
  assert.ok(html.includes('const tourStops=[["home","Seluruh kantor"]'));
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

test("guided camera tour covers all ten published office navigation stops in order", () => {
  const expected = ["home", "lobby", "research", "production", "quality", "meeting", "prayer", "garden", "server", "cafe"];
  const match = html.match(/const tourStops=\[(.*?)\];let tourIndex/s);
  assert.ok(match, "tour stop list exists");
  for (const id of expected) assert.ok(match[1].includes('["' + id + '"'));
  assert.equal((match[1].match(/\["/g) || []).length, expected.length);
});

test("public office resets omitted roles to unknown on partial telemetry snapshots", () => {
  assert.ok(html.includes('activity=Object.fromEntries(roles.map(([id])=>[id,"unknown"]));\nconst freshness='));
  assert.ok(html.includes("renderActivityControls();"));
});

test("public office clears stale activity and summary when telemetry is unavailable", () => {
  assert.ok(html.includes("function markUnavailable()"));
  assert.ok(html.includes('["active","waiting","published","attention"].forEach(id=>$(id).textContent="—")'));
  assert.ok(html.includes('c.indicator.visible=false'));
  assert.ok(html.includes('screen.material.color.setHex(0x37474f)'));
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

test("modern office layout contains the complete multi-floor architectural plan", async () => {
  for (const room of ["RESEPSIONIS", "LOUNGE TAMU", "RUANG RAPAT · 13 KURSI", "MUSHOLLA", "WUDHU", "TOILET", "RUANG SERVER", "KAFE & PANTRY", "RISET & PENGEMBANGAN", "STUDIO PRODUKSI", "QUALITY CONTROL", "RUANG CEO", "KOORDINASI", "ARSIP & ANALITIK", "LIFT", "TANGGA TERBUKA", "ROOFTOP GARDEN · OPEN AIR"]) {
    assert.ok(officeLayout.includes(room), "missing office room: " + room);
  }
  assert.ok(officeLayout.includes("const floorY = [0, 4.25, 8.5]"));
  assert.ok(officeLayout.includes("const roof=floorY[2]+4.25"));
  assert.ok(officeLayout.includes("new THREE.Vector3(0,0,-.92).applyAxisAngle(new THREE.Vector3(0,1,0),rot)"), "chair-side employee placement must rotate with each workstation");
  assert.ok(officeLayout.includes("new THREE.Vector3(0,1.6,.95).applyAxisAngle(new THREE.Vector3(0,1,0),rot)"), "monitor and workflow positions must follow workstation orientation");
  assert.ok(officeLayout.includes("scr.position.set(0,1.55,.99);scr.rotation.y=Math.PI;desk.add(scr);SC.push(scr)"), "monitor screens must sit outside the opaque monitor housing");
  assert.ok(officeLayout.includes("for(let row=0;row<3;row++)for(let col=0;col<10;col++)"), "workstations include keyboard details");
  assert.ok(officeLayout.includes("chairBase.position.set(0,.08,-.62)"), "workstations include detailed chair bases");
  assert.ok(officeLayout.includes("floorY[2]+.035"), "leadership floor includes room-specific flooring");
  assert.ok(officeLayout.includes("const roofDeck=new THREE.Mesh(new THREE.BoxGeometry(34,.22,24),mat(0xc8d8c8,{transparent:true,opacity:.18,depthWrite:false,roughness:.88}))"), "roof must be a translucent cutaway so it does not hide the work floors");
  assert.ok(html.includes("phi=innerWidth<700?1.08:1.22,dist=innerWidth<700?74:43,target=new THREE.Vector3(0,6,0)"), "public camera must frame the building for mobile and desktop");
  assert.ok(html.includes("camera.fov=innerWidth<700?60:45"), "portrait view must widen its field of view to fit the office building");
  assert.ok(html.includes("theta=innerWidth<700?.02:.5"), "portrait view must use a front-facing camera angle to reduce the building width");
  const ceo = fs.readFileSync(new URL("../private/ceo-dashboard.html", import.meta.url), "utf8");
  assert.ok(ceo.includes("ph=innerWidth<700?1.08:1.22,dist=innerWidth<700?74:43,tgt=new THREE.Vector3(0,6,0)"), "CEO camera must use the same responsive cutaway framing");
  assert.ok(ceo.includes("cam.fov=w<700?60:45"), "CEO dashboard must fit the cutaway on portrait mobile screens");
  assert.ok(ceo.includes("th=innerWidth<700?.02:.5"), "CEO mobile camera must reduce horizontal clipping");
  assert.ok(officeLayout.includes("const RS=Object.fromEntries(Array.from({length:12}"));
  const module = await import("data:text/javascript;base64," + Buffer.from(officeLayout).toString("base64"));
  assert.equal(typeof module.buildModernOffice, "function");
});
test("public office keeps every procedural employee grounded instead of swinging legs in place", () => {
  assert.ok(html.includes("const stride=0"), "stationary desk and standing poses must not fake walking by sliding feet");
  assert.ok(html.includes("c.group.position.y=c.baseY"), "employees return to their exact floor height");
  assert.equal(html.includes("gltfMixers"), false, "the active public scene does not animate legacy GLB overrides");
});
