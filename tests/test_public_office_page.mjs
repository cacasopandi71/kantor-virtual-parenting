import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import vm from "node:vm";

const html = fs.readFileSync(new URL("../public/office.html", import.meta.url), "utf8");
const engine = fs.readFileSync(new URL("../public/js/virtual-office-engine.js", import.meta.url), "utf8");
const publicOfficeApi = fs.readFileSync(new URL("../api/public-office.mjs", import.meta.url), "utf8");

test("public office uses the shared interactive Three.js 3D engine", () => {
  assert.ok(html.includes('/vendor/three-r128.min.js'));
  assert.equal(html.includes("cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"), false);
  assert.ok(html.includes("createVirtualOfficeEngine"));
  assert.ok(html.includes("virtual-office-engine.js"));
  for (const room of ["Musholla", "Ruang Rapat", "Ruang Server", "Kafe", "Taman Santai", "Ruang Kerja"]) assert.ok(engine.includes(room));
  for (const marker of ["Riset & Pengembangan", "Studio Produksi", "Quality Control", "Lobi & Resepsionis", "addGlassDoor(-4.4,2.05,4.25)", "addGlassDoor(2.8,.25,1.95)", "glassWall(2.8,2.2,5.6,2.2,[[.8,2.2]])", "addHorizontalGlassDoor(2.2,3.6,5.0)", "const lobbyFloor=", "const carpet=", "carpet(4.2,2.65,0xb9cbd2,-2,8.05)", "doorGlass", "const wayfinding=", "01", "02", "03"]) assert.ok(engine.includes(marker), "department suite geometry includes " + marker);
  assert.ok(html.includes('view([-7.2,1.25,0],12.5'));
  assert.ok(html.includes('view([-.8,1.25,0],14'));
  assert.ok(html.includes('view([4.2,1.25,-2],9.8'));
  assert.ok(html.includes('view([4.2,1.35,4.15],7.8'));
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
  assert.ok(engine.includes("bumpScale:.018"), "skin material includes subtle surface relief");
  assert.ok(engine.includes("warmBounce"), "office lighting includes warm indirect bounce");
  assert.ok(engine.includes("Conference chairs receive upholstered backs"), "meeting room includes detailed seating");
  assert.ok(engine.includes("Object.values(RS).forEach(([x,z])=>"), "meeting chairs use the room position coordinates");
  assert.ok(engine.includes("Architectural dressing"), "lobby includes architectural decor");
  assert.ok(engine.includes("return {group,hip,arms,forearms}"), "avatar arms include articulated forearms");
  assert.ok(html.includes("c.forearms.forEach"), "public activity animates the forearms");
  assert.ok(ceo.includes("forearms:a.forearms"), "CEO renderer receives the articulated forearms");
  assert.ok(engine.includes("Desktop tower, shallow drawer, mouse pad and mouse"), "workstations include additional equipment detail");
  assert.ok(engine.includes("new THREE.CanvasTexture(woodCanvas)"), "workstation desks use a shared lightweight wood-grain texture");
  assert.ok(engine.includes("Tiny webcam and restrained UI panels"), "workstation monitors include subtle hardware and display details");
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
  assert.ok(html.includes("const {group,hip,arms,forearms}=avatar"));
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
  assert.ok(html.includes('c.group.position.y=0;c.indicator.material.opacity=1'));
});

test("public workstations reflect only the received role activity state", () => {
  assert.ok(html.includes("SC:screens"));
  assert.ok(html.includes("const screen=screens[seat[i]]"));
  assert.ok(html.includes('screen.material.color.setHex(state==="unknown"?0x37474f:statusColors[state])'));
});

test("public workstation status mapping follows the same anonymous role-to-desk assignment", () => {
  assert.ok(html.includes("const seat=[0,1,2,3,4,7,5,6,8,11,9,10]"));
  assert.ok(html.includes("const screen=screens[seat[i]]"));
  assert.ok(html.includes('state==="unknown"?0x37474f:statusColors[state]'));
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

test("guided camera tour covers all eighteen published office navigation stops in order", () => {
  const expected = ["home", "parking", "lobby", "research", "production", "quality", "meeting", "prayer", "garden", "server", "cafe", "training", "library", "podcast", "creative", "executive", "lounge", "focus"];
  const start = html.indexOf("const tourStops=[");
  const end = html.indexOf("];let tourIndex", start);
  assert.ok(start >= 0 && end > start, "guided tour stop list exists");
  const list = html.slice(start + "const tourStops=[".length, end);
  const ids = list.split('["').slice(1).map(item => item.split('"')[0]);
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


test("avatar asset URLs are restricted to same-origin GLB/GLTF files", async () => {
  const engineModule = await import("data:text/javascript;base64," + Buffer.from(engine).toString("base64"));
  const validate = engineModule.validateAvatarAssetUrl;
  assert.equal(validate("/assets/avatars/employee.glb", "https://office.example"), "https://office.example/assets/avatars/employee.glb");
  assert.equal(validate("https://office.example/assets/avatars/employee.gltf", "https://office.example"), "https://office.example/assets/avatars/employee.gltf");
  assert.throws(() => validate("https://cdn.example/employee.glb", "https://office.example"), /same origin/i);
  assert.throws(() => validate("//cdn.example/employee.glb", "https://office.example"), /same origin/i);
  assert.throws(() => validate("/assets/avatars/employee.obj", "https://office.example"), /\.glb or \.gltf/i);
  assert.throws(() => validate("javascript:alert(1)", "https://office.example"), /same origin/i);
});


test("expanded campus navigation opens leadership, lounge, focus and parking views", () => {
  for (const id of ["executive", "lounge", "focus", "parking"]) {
    assert.ok(html.includes('id="' + id + '"'), id + " navigation control exists");
    assert.ok(html.includes('$("' + id + '").onclick=()=>view('), id + " navigation opens a camera view");
  }
  for (const room of ["Ruang Direksi", "Lounge Karyawan", "Ruang Fokus & Tenang", "Area Parkir & Drop-off"]) assert.ok(engine.includes(room));
});


test("campus annex uses open glazed facades, architectural identity and landscaped arrival details", () => {
  for (const marker of [
    "const facadeMetal=", "Full-height glazing is inset", "Vertical sun-shading fins",
    "ALBIRUNI STUDIO", "Area Parkir & Drop-off", "Arrival paving",
    "Architectural planters", "Exterior stair-free ramp"
  ]) assert.ok(engine.includes(marker), "campus detailing includes " + marker);
  assert.equal(engine.split("box(.16,2.7,10.5,annexWall,28,1.35,-6.75)").length - 1, 1,
    "the north annex partition is not duplicated");
});


test("campus guided tour exposes exactly eighteen unique destination IDs", () => {
  const start = html.indexOf("const tourStops=[");
  const end = html.indexOf("];let tourIndex", start);
  assert.ok(start >= 0 && end > start, "guided tour stop list exists");
  const list = html.slice(start + "const tourStops=[".length, end);
  const ids = list.split('["').slice(1).map(item => item.split('"')[0]);
  const ids = match[1].split('["').slice(1).map(item => item.split('"')[0]);
  assert.equal(ids.length, 18, "all campus destinations are included");
  assert.equal(new Set(ids).size, 18, "destination IDs are unique");
  for (const id of ["home", "parking", "training", "library", "podcast", "creative", "executive", "lounge", "focus"]) assert.ok(ids.includes(id), id + " is in the guided tour");
});
