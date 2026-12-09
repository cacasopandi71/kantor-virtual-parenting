/** Shared 3D renderer, camera, lighting and avatar primitives. No private dashboard data. */
export function createVirtualOfficeEngine({THREE,canvas,alpha=false,background=0xdcebf0,fog=true,shadows=false}={}){
 if(!THREE||!canvas)throw new TypeError("Three.js and a canvas are required");
 const renderer=new THREE.WebGLRenderer({canvas,antialias:true,alpha,powerPreference:"high-performance"});
 const mobileViewport=typeof globalThis.matchMedia==="function"&&globalThis.matchMedia("(max-width: 700px)").matches;
 renderer.setPixelRatio(Math.min(globalThis.devicePixelRatio||1,mobileViewport?1.35:1.65));
 renderer.outputEncoding=THREE.sRGBEncoding;
 renderer.toneMapping=THREE.ACESFilmicToneMapping;
 renderer.toneMappingExposure=.98;
 renderer.physicallyCorrectLights=true;
 renderer.shadowMap.enabled=Boolean(shadows);
 if(shadows){renderer.shadowMap.type=THREE.PCFSoftShadowMap;}
 const scene=new THREE.Scene();if(background!==null)scene.background=new THREE.Color(background);
 if(fog&&background!==null)scene.fog=new THREE.Fog(background,58,125);
 const camera=new THREE.PerspectiveCamera(45,1,.1,180);
 scene.add(new THREE.HemisphereLight(0xf3f7ff,0x75695e,alpha ? .95 : 1.05));
 const sun=new THREE.DirectionalLight(0xfff1dc,alpha ? 1.0 : 1.45);
 sun.position.set(9,18,11);sun.castShadow=Boolean(shadows);
 if(shadows){sun.shadow.mapSize.set(1536,1536);sun.shadow.camera.near=.5;sun.shadow.camera.far=75;sun.shadow.camera.left=-28;sun.shadow.camera.right=28;sun.shadow.camera.top=28;sun.shadow.camera.bottom=-28;sun.shadow.bias=-.00018;sun.shadow.normalBias=.025;}
 scene.add(sun);
 const fill=new THREE.DirectionalLight(0xd8eaff,alpha ? .24 : .36);fill.position.set(-12,9,-8);scene.add(fill);
 const material=(color,options={})=>new THREE.MeshStandardMaterial({color,roughness:.78,...options});
 let sharedSkinDetailTexture=null;
 function buildOfficeEnvironment({THREE,scene,box,label,avatarCount=12}={}){
  if(!THREE||!scene||!box||!label)throw new TypeError("Scene, geometry and label adapters are required");
  const MX=-14;
  box(40,.3,24,0xa9cdd3,0,-.15,0);
  function tree(x,z){
   box(.34,1.35,.34,0x765038,x,.675,z);
   const trunkCap=new THREE.Mesh(new THREE.SphereGeometry(.22,12,10),new THREE.MeshStandardMaterial({color:0x8a6245,roughness:.96}));trunkCap.position.set(x,1.18,z);scene.add(trunkCap);
   const foliage=new THREE.MeshStandardMaterial({color:0x477e56,roughness:.94});
   [[0,1.95,0,1.05,.9,.95],[-.48,1.8,.08,.68,.68,.7],[.48,1.82,-.04,.72,.72,.72],[0,2.38,-.12,.72,.68,.72]].forEach(([dx,y,dz,sx,sy,sz])=>{
    const leaf=new THREE.Mesh(new THREE.SphereGeometry(1,18,14),foliage);leaf.position.set(x+dx,y,z+dz);leaf.scale.set(sx,sy,sz);leaf.castShadow=true;scene.add(leaf);
   });
  }
  [[-18,10],[18.5,10],[-18,-10],[9,-10],[-10.5,11.5]].forEach(p=>tree(p[0],p[1]));
  // Musholla and prayer rows
  box(7.4,.12,9.4,0x2f7d5b,MX,.06,0);
  [[-3.6,-4.6],[-3.6,4.6],[3.6,-4.6],[3.6,4.6]].forEach(p=>box(.3,3.6,.3,0xf2efe6,MX+p[0],1.8,p[1]));
  box(8,.3,10,0xf2efe6,MX,3.75,0);
  const dome=new THREE.Mesh(new THREE.SphereGeometry(1.9,24,12,0,Math.PI*2,0,Math.PI/2),new THREE.MeshStandardMaterial({color:0xd4a73a,metalness:.3,roughness:.75}));dome.position.set(MX,3.9,0);scene.add(dome);
  box(.25,3.6,9.4,0xf2efe6,MX-3.7,1.8,0);box(.35,2.4,1.6,0x1e5a42,MX-3.5,1.2,0);box(.4,.4,1.6,0xd4a73a,MX-3.45,2.55,0);
  box(7.4,1.2,.2,0xf2efe6,MX,.6,-4.7);box(7.4,1.2,.2,0xf2efe6,MX,.6,4.7);label("Musholla",null,MX,5.9,0,2.4);
  const PR=[];for(let i=0;i<avatarCount;i++){const row=i<6?0:1,col=row?i-6:i;PR.push([MX+(row?1.4:.2),row?-2.4+col*1.2:-3+col*1.2])}
  PR.forEach((p,i)=>{p[0]=MX-1.2+(i<6?1.2:2.6)});
  const IMAM=[MX-2.4,0];PR.concat([IMAM]).forEach((p,i)=>box(1.5,.03,.6,i%2?0xc9d6a3:0xe3c27a,p[0]-.1,.14,p[1]));
  // Pool, garden and cafe
  const PX=14.5,PZ=-5;const water=new THREE.Mesh(new THREE.BoxGeometry(7,.4,5),new THREE.MeshStandardMaterial({color:0x4cc9f0,transparent:true,opacity:.8,roughness:.25}));water.position.set(PX,.2,PZ);scene.add(water);
  [[7.4,.3,PZ-2.6],[7.4,.3,PZ+2.6]].forEach(p=>box(7.4,.5,.3,0xffffff,PX,.25,p[2]));[-3.6,3.6].forEach(dx=>box(.3,.5,5.5,0xffffff,PX+dx,.25,PZ));label("Kolam Renang",null,PX,3.2,PZ,2.8);
  [12.5,14.5,16.5].forEach(x=>{box(1.1,.3,1.9,0xffd6a5,x,.2,-1.1);box(1.1,.5,.3,0xffd6a5,x,.5,-.2);box(1.7,.45,.9,0xe07a5f,x,.25,6.5);box(1.7,.6,.25,0xc8553d,x,.65,7.1)});
  box(2,.35,1,0xf2efe6,14.5,.2,4.7);label("Taman Santai",null,14.5,3,6.5,2.8);
  box(4.4,1,.9,0x8d6e63,3.1,.5,8.9);box(4.6,.1,1.1,0xd7ccc8,3.1,1.05,8.9);label("Kafe",null,3.1,3,8.9,1.6);
  box(1.4,.45,.8,0x8d6e63,8.5,.22,8.3);label("Kursi Taman",null,8.5,2.4,8.3,2.2);
  // Main office shell, glass partitions and rooms
  box(20.2,.04,12.4,0x7d8f99,.1,.02,0);box(18,.045,2.2,0x5d7480,0,.025,0);
  function glassWall(x0,z0,x1,z1,gaps=[]){
   const horizontal=Math.abs(z1-z0)<1e-6,length=horizontal?x1-x0:z1-z0;let points=[],offset=0;
   gaps.forEach(g=>{points.push([offset,g[0]]);offset=g[1];const w=g[1]-g[0];box(horizontal ? w : .24,.7,horizontal ? .24 : w,0xf4f7f8,horizontal ? x0+(g[0]+g[1])/2 : x0,2.85,horizontal ? z0 : z0+(g[0]+g[1])/2)});
   points.push([offset,length]);
   points.forEach(p=>{const w=p[1]-p[0],center=p[0]+w/2,X=horizontal ? x0+center : x0,Z=horizontal ? z0 : z0+center,W=horizontal ? w : .2,D=horizontal ? .2 : w;
    box(W,1,D,0xf4f7f8,X,.5,Z);
    const glass=new THREE.Mesh(new THREE.BoxGeometry(W,2.2,D),new THREE.MeshStandardMaterial({color:0xb8dce7,transparent:true,opacity:.24,depthWrite:false,roughness:.16,metalness:.12}));glass.position.set(X,2.1,Z);scene.add(glass);
    // Slim anodized-aluminium mullions make the glass partitions read as built architecture.
    const frame=0x9aaeb5;
    if(horizontal){box(.055,2.2,.055,frame,X-W/2,2.1,Z);box(.055,2.2,.055,frame,X+W/2,2.1,Z);}
    else{box(.055,2.2,.055,frame,X,2.1,Z-D/2);box(.055,2.2,.055,frame,X,2.1,Z+D/2);}
    box(W,.045,D,0xe7eef0,X,1.03,Z);
    box(W,.15,D,0xf4f7f8,X,3.27,Z);
   });
  }
  glassWall(-10,-6.2,10.2,-6.2);glassWall(-10,6.2,10.2,6.2,[[12.5,14.5]]);
  glassWall(-10,-6.2,-10,6.2,[[5.3,7.1]]);glassWall(10.2,-6.2,10.2,6.2,[[5.3,7.1]]);
  // Three genuinely separate department suites: research, production and quality control.
  // Each divider has a generous doorway; transparent panels preserve daylight and sight lines.
  const frameMetal=new THREE.MeshStandardMaterial({color:0x82969e,metalness:.42,roughness:.38});
  const doorGlass=new THREE.MeshStandardMaterial({color:0xb9dce5,transparent:true,opacity:.38,depthWrite:false,roughness:.18,metalness:.12});
  function addGlassDoor(x,z0,z1){
   const width=z1-z0,mid=(z0+z1)/2;
   box(.13,2.28,.13,0x82969e,x,1.14,z0);
   box(.13,2.28,.13,0x82969e,x,1.14,z1);
   box(.13,.13,width+.13,0x82969e,x,2.28,mid);
   const hinge=new THREE.Group();hinge.position.set(x,0,z0);hinge.rotation.y=-.62;scene.add(hinge);
   const leaf=new THREE.Mesh(new THREE.BoxGeometry(.065,2.12,width-.12),doorGlass);
   leaf.position.set(0,1.06,(width-.12)/2);leaf.castShadow=true;hinge.add(leaf);
   const handle=new THREE.Mesh(new THREE.SphereGeometry(.055,10,8),frameMetal);
   handle.position.set(.09,1.02,width-.32);hinge.add(handle);
   box(.18,.035,width,0xc5d2d6,x,.055,mid);
  }
  // The door openings are aligned to the same central circulation aisle.
  glassWall(-4.4,-6.2,-4.4,6.2,[[2.05,4.25]]);
  glassWall(2.8,-6.2,2.8,6.2,[[.25,1.95]]);
  addGlassDoor(-4.4,2.05,4.25);
  addGlassDoor(2.8,.25,1.95);
  // A dedicated reception vestibule sits just inside the public entrance, outside the work suites.
  glassWall(2.8,2.2,5.6,2.2,[[.8,2.2]]);
  function addHorizontalGlassDoor(z,x0,x1){
   const width=x1-x0,hinge=new THREE.Group();hinge.position.set(x0,0,z);hinge.rotation.y=.58;scene.add(hinge);
   const leaf=new THREE.Mesh(new THREE.BoxGeometry(width-.12,2.12,.065),doorGlass);
   leaf.position.set((width-.12)/2,1.06,0);leaf.castShadow=true;hinge.add(leaf);
   const handle=new THREE.Mesh(new THREE.SphereGeometry(.055,10,8),frameMetal);
   handle.position.set(width-.3,1.02,.09);hinge.add(handle);
   box(.13,2.28,.13,0x82969e,x0,1.14,z);box(.13,2.28,.13,0x82969e,x1,1.14,z);
   box(width,.13,.13,0x82969e,(x0+x1)/2,2.28,z);
  }
  addHorizontalGlassDoor(2.2,3.6,5.0);
  // A warm stone-toned floor insert identifies the lobby without adding heavy geometry.
  const lobbyFloor=new THREE.Mesh(new THREE.BoxGeometry(2.65,.035,3.85),new THREE.MeshStandardMaterial({color:0xd9c9b5,roughness:.96}));
  lobbyFloor.position.set(4.2,.057,4.18);lobbyFloor.receiveShadow=true;scene.add(lobbyFloor);
  // Subtle wayfinding plates and flush floor inlays make each entrance legible from the corridor.
  const wayfinding=(x,z,color,code,name)=>{
   box(.07,.42,1.42,0xe9eef0,x,2.55,z);
   box(.025,.055,1.08,color,x-.045,2.69,z);
   label(code+" · "+name,null,x-.08,2.38,z,1.35);
   box(.9,.018,.12,color,x<0?-4.4:2.8,.078,3.15);
  };
  wayfinding(-4.53,4.95,0x7b9b8b,"01","RISET");
  wayfinding(-4.27,1.35,0xb58a62,"02","PRODUKSI");
  wayfinding(2.67,1.1,0x7195a5,"03","QUALITY");
  // Softly differentiated floor finishes visually define each department without heavy geometry.
  const carpet=(x,width,color,zCenter=0,depth=12.05)=>{const m=new THREE.Mesh(new THREE.BoxGeometry(width-.12,.035,depth),new THREE.MeshStandardMaterial({color,roughness:.98}));m.position.set(x,.055,zCenter);m.receiveShadow=true;scene.add(m)};
  carpet(-7.2,5.45,0xb8c9c1); // Riset: calm sage.
  carpet(-.8,7.05,0xc8c0b2); // Produksi: warm neutral.
  carpet(4.2,2.65,0xb9cbd2,-2,8.05); // Quality Control ends at the lobby partition.
  label("Riset & Pengembangan",null,-7.2,3.75,-1.8,3.4);
  label("Studio Produksi",null,-.8,3.75,-1.8,3.0);
  label("Quality Control",null,4.2,3.75,-1.8,2.7);
  // Department-specific fixtures: research planning board, production acoustic treatment,
  // and a QC review display. These are fixed lightweight meshes, not per-frame effects.
  box(2.25,1.45,.08,0xf2eee4,-7.35,2.05,-6.02);
  [-8.1,-7.55,-7.0,-6.45].forEach((x,i)=>box(.32,.52,.035,[0x7b9b8b,0xd9a441,0x7195a5,0xc47d68][i],x,2.08,-5.95));
  [-2.7,-1.9,-1.1,-.3,.5,1.3].forEach((x,i)=>box(.48,.82,.09,i%2?0x667c86:0x82969e,x,2.35,-6.0));
  box(1.9,1.15,.07,0x172b35,4.2,2.05,-6.02);
  box(1.72,.92,.025,0x75aeb9,4.2,2.05,-5.97);
  glassWall(5.6,-6.2,5.6,-2.2);glassWall(5.6,-2.2,10.2,-2.2,[[1.6,3.2]]);
  label("Ruang CEO",null,8,3.6,-4.2,2.2);
  label("Ruang Kerja",null,-2,4,-6.2,2.4);
  box(5,1.6,.08,0xffffff,-3,2.2,-6.05);label("Papan Alur Kerja","Tren, Skrip, Cek, Video, Tayang",-3,2.2,-5.9,3.8);
  const clock=new THREE.Mesh(new THREE.CylinderGeometry(.35,.35,.06,24),new THREE.MeshStandardMaterial({color:0xffffff}));clock.rotation.x=Math.PI/2;clock.position.set(3.2,2.5,-6.05);scene.add(clock);
  box(.04,.28,.03,0x222222,3.2,2.56,-6);box(.2,.04,.03,0x222222,3.28,2.5,-6);
  box(2.4,2.2,.5,0x8d6e63,-8.6,1.1,-5.8);[0xe76f51,0x2a9d8f,0xe9c46a,0x3d5a80,0xb5838d,0x588157].forEach((c,i)=>box(.3,.5,.3,c,-9.5+i*.35,1.55,-5.5));
  function plant(x,z){
   const ceramic=new THREE.MeshStandardMaterial({color:0x9c6949,roughness:.72});
   const pot=new THREE.Mesh(new THREE.CylinderGeometry(.3,.22,.5,20),ceramic);pot.position.set(x,.25,z);pot.castShadow=true;pot.receiveShadow=true;scene.add(pot);
   const soil=new THREE.Mesh(new THREE.CylinderGeometry(.255,.255,.035,18),new THREE.MeshStandardMaterial({color:0x3d3027,roughness:1}));soil.position.set(x,.505,z);scene.add(soil);
   const stemMat=new THREE.MeshStandardMaterial({color:0x477b4e,roughness:.95});
   for(let i=0;i<7;i++){
    const angle=i*Math.PI*2/7;
    const leaf=new THREE.Mesh(new THREE.SphereGeometry(1,14,10),stemMat);
    leaf.position.set(x+Math.cos(angle)*.28,1.02+(i%3)*.13,z+Math.sin(angle)*.28);
    leaf.scale.set(.16,.42,.12);leaf.rotation.z=-Math.cos(angle)*.45;leaf.rotation.x=Math.sin(angle)*.4;leaf.castShadow=true;scene.add(leaf);
   }
   const crown=new THREE.Mesh(new THREE.SphereGeometry(.2,14,10),stemMat);crown.position.set(x,1.25,z);scene.add(crown);
  }
  plant(-9.3,1.8);plant(9.7,2.8);plant(-6.2,-5.5);plant(-9.3,-3.5);
  box(.55,1.1,.55,0xffffff,-.4,.55,-5.8);const cooler=new THREE.Mesh(new THREE.CylinderGeometry(.18,.18,.4,12),new THREE.MeshStandardMaterial({color:0x4cc9f0,transparent:true,opacity:.8}));cooler.position.set(-.4,1.3,-5.8);scene.add(cooler);
  box(4.4,1,.7,0x8d6e63,2.7,.5,-5.8);box(4.6,.06,.8,0xf2efe6,2.7,1.03,-5.8);box(.5,.6,.4,0x222b30,1.5,1.36,-5.8);box(.7,.05,.45,0x90a4ae,3.4,1.07,-5.8);box(.8,1.8,.7,0xdfe6e9,5,.9,-5.7);label("Pantry",null,2.7,2.7,-5.8,1.6);
  // Reception counter and guest seating are now contained inside the separated lobby.
  box(.68,1.05,1.55,0xe9e2d0,5.05,.52,4.55);box(.76,.08,1.62,0x37474f,5.05,1.07,4.55);
  box(.48,.48,.035,0x1c2b33,5.05,1.38,4.18);label("Lobi & Resepsionis",null,4.2,2.65,4.12,2.45);
  box(1.05,.34,.48,0x8d6e63,5.0,.32,3.15);box(1.05,.42,.12,0x6d4c41,5.0,.66,2.93);
  box(.42,.38,.42,0xd6c7b6,3.15,.19,3.12);plant(3.15,3.8);plant(5.2,5.45);
  glassWall(5.8,2.2,5.8,6.2);glassWall(5.8,2.2,10.2,2.2,[[.2,1.2]]);label("Ruang Rapat",null,8,3.7,4.2,2.2);
  box(2.8,.1,1.2,0x8d6e63,8,.85,4.2);box(.15,.8,.9,0x6d4c41,6.9,.4,4.2);box(.15,.8,.9,0x6d4c41,9.1,.4,4.2);
  box(2.2,1.1,.06,0x111c24,8,2,6.1);box(2,.9,.02,0x4cc9f0,8,2,6.06);
  const RS={0:[9.7,4.2,-Math.PI/2],11:[6.3,4.2,Math.PI/2],1:[7,3.05,0],2:[8,3.05,0],3:[9,3.05,0],4:[7,5.35,Math.PI],10:[8,5.35,Math.PI],7:[9,5.35,Math.PI]};
  Object.values(RS).forEach(p=>box(.6,.08,.6,0x37474f,p[0],.36,p[1]));
  // Recessed-style ceiling luminaires add a believable warm office-light layer.
  const lampBody=new THREE.MeshStandardMaterial({color:0xe7edf0,roughness:.55,metalness:.18});
  const lampGlow=new THREE.MeshStandardMaterial({color:0xfff1d6,emissive:0xffdca0,emissiveIntensity:1.15,roughness:.38});
  [[-7,-3.8],[-2,-3.8],[3,-3.8],[-7,0],[ -2,0],[3,0],[-7,3.8],[-2,3.8],[3,3.8]].forEach(([x,z])=>{
   const housing=new THREE.Mesh(new THREE.BoxGeometry(1.55,.08,.42),lampBody);housing.position.set(x,3.48,z);scene.add(housing);
   const diffuser=new THREE.Mesh(new THREE.BoxGeometry(1.38,.025,.31),lampGlow);diffuser.position.set(x,3.425,z);scene.add(diffuser);
  });
  // Shared server room shell. Private CEO-only rack screens are added by the CEO page.
  box(8.5,.04,5.5,0x3a4750,-4.75,.02,9.05);box(.9,2,1,0x5c6bc0,-8.3,1,10.9);
  glassWall(-9,11.8,-.5,11.8,[[3.5,4.7]]);glassWall(-9,6.3,-9,11.8);glassWall(-.5,6.3,-.5,11.8);
  label("Ruang Server",null,-4.75,4,9.05,2.6);
  // Apply a restrained material-led realistic finish to opaque architectural materials.
  // Transparent glass and textured surfaces retain their authored PBR appearance.
  const styledMaterials=new Set();
  scene.traverse(node=>{
   if(!node.isMesh)return;
   const materials=Array.isArray(node.material)?node.material:[node.material];
   materials.filter(Boolean).forEach(m=>{
    if(styledMaterials.has(m)||!m.color||m.transparent||m.map||m.emissiveIntensity>0)return;
    styledMaterials.add(m);
    const hsl={};m.color.getHSL(hsl);
    m.color.setHSL(hsl.h,Math.min(.88,hsl.s*.98+.008),Math.min(.84,Math.max(.2,hsl.l+.025)));
    if("roughness" in m)m.roughness=Math.max(.48,m.roughness??.78);
    if("metalness" in m)m.metalness=Math.min(.32,m.metalness??0);
    m.needsUpdate=true;
   });
  });
  return {MX,PR,IMAM,RS};
 }
 function buildWorkstations({THREE,scene,box,colors}={}){
  if(!THREE||!scene||!box||!Array.isArray(colors))throw new TypeError("Workstation scene and colors are required");
  const SC=[],POS=[],WK=[];
  // One shared, subtle wood-grain texture keeps the desks tactile without multiplying texture memory.
  const woodCanvas=document.createElement("canvas");woodCanvas.width=256;woodCanvas.height=256;
  const woodCtx=woodCanvas.getContext("2d");
  const woodGradient=woodCtx.createLinearGradient(0,0,0,256);woodGradient.addColorStop(0,"#b18b68");woodGradient.addColorStop(.5,"#98714f");woodGradient.addColorStop(1,"#a98260");
  woodCtx.fillStyle=woodGradient;woodCtx.fillRect(0,0,256,256);
  for(let i=0;i<58;i++){const y=(i*47)%256;woodCtx.strokeStyle=i%3===0?"rgba(54,34,22,.16)":"rgba(244,218,184,.12)";woodCtx.lineWidth=i%7===0?2:1;woodCtx.beginPath();woodCtx.moveTo(0,y);woodCtx.bezierCurveTo(70,y-5,170,y+5,256,y+(i%5)-2);woodCtx.stroke();}
  const woodTexture=new THREE.CanvasTexture(woodCanvas);woodTexture.wrapS=THREE.RepeatWrapping;woodTexture.wrapT=THREE.RepeatWrapping;woodTexture.repeat.set(2,1);woodTexture.encoding=THREE.sRGBEncoding;
  const woodMaterial=new THREE.MeshStandardMaterial({color:0xffffff,map:woodTexture,roughness:.7,metalness:.025});
  function desk(x,z,rot,color,big=false){
   const group=new THREE.Group();group.position.set(x,0,z);group.rotation.y=rot;scene.add(group);
   const desktop=new THREE.Mesh(new THREE.BoxGeometry(big?2.6:2,.12,1.1),woodMaterial);desktop.position.set(0,.85,1.2);desktop.castShadow=true;desktop.receiveShadow=true;group.add(desktop);
   [[-.9,.75],[.9,.75],[-.9,1.65],[.9,1.65]].forEach(p=>box(.1,.85,.1,0x7a8c93,p[0],.42,p[1],group));
   // Monitor with a slim bezel, stand and a soft emissive display.
   box(1,.65,.06,0x17232b,0,1.45,1.5,group);
   // Tiny webcam and restrained UI panels make the display read as an active workstation.
   box(.075,.035,.025,0x46545b,0,1.79,1.52,group);
   box(.018,.018,.012,0x63c7d8,.012,1.79,1.538,group);
   box(.76,.025,.008,0x4c6875,0,1.7,1.48,group);
   box(.095,.34,.008,0x344c58,-.36,1.43,1.48,group);
   box(.27,.065,.008,0x8fb7bd,.13,1.55,1.48,group);
   box(.27,.065,.008,0x789ca8,.13,1.42,1.48,group);
   box(.46,.035,.008,0x5f8790,.08,1.29,1.48,group);
   box(.12,.28,.1,0x64747c,0,1.08,1.48,group);
   box(.42,.035,.24,0x45545b,0,.94,1.48,group);
   // Ergonomic chair: upholstered seat/back, pedestal and five-point base.
   box(.78,.14,.68,0x33434c,0,.43,0,group);
   box(.76,.7,.14,0x40535e,0,.84,-.38,group);
   box(.62,.5,.07,0x536a76,0,.91,-.29,group);
   const chairStem=new THREE.Mesh(new THREE.CylinderGeometry(.055,.075,.3,12),new THREE.MeshStandardMaterial({color:0x78868c,metalness:.72,roughness:.32}));chairStem.position.set(0,.22,0);group.add(chairStem);
   const chairBase=new THREE.Mesh(new THREE.CylinderGeometry(.34,.34,.055,20),new THREE.MeshStandardMaterial({color:0x596970,metalness:.68,roughness:.38}));chairBase.position.set(0,.07,0);group.add(chairBase);
   // Keyboard, mouse and monitor details.
   box(.72,.045,.25,0x303a40,0,.94,1.05,group);
   box(.61,.012,.035,0x829097,0,.969,.98,group);
   box(.61,.012,.035,0x829097,0,.969,1.05,group);
   box(.61,.012,.035,0x829097,0,.969,1.12,group);
   // Desktop tower, shallow drawer, mouse pad and mouse add practical workstation detail.
   box(.32,.58,.42,0x52636b,-.78,.39,1.45,group);
   box(.34,.035,.44,0x8b9aa0,-.78,.72,1.45,group);
   box(.68,.08,.58,0x9b8068,.48,.66,.68,group);
   box(.25,.025,.32,0x59666c,.52,.94,.96,group);
   const mouse=new THREE.Mesh(new THREE.SphereGeometry(1,14,10),new THREE.MeshStandardMaterial({color:0x9aa7ad,roughness:.48}));mouse.position.set(.52,.98,.96);mouse.scale.set(.065,.035,.095);group.add(mouse);
   box(.12,.025,.17,0x59666c,.48,.94,1.02,group);
   const screen=new THREE.Mesh(new THREE.PlaneGeometry(.9,.55),new THREE.MeshStandardMaterial({color,emissive:color,emissiveIntensity:.12,roughness:.35,metalness:.08}));
   screen.position.set(0,1.45,1.469);screen.rotation.y=Math.PI;group.add(screen);SC.push(screen);
   POS.push(new THREE.Vector3(x+Math.sin(rot)*1.5,1.6,z+Math.cos(rot)*1.5));
  }
  for(let i=0;i<11;i++){const row=i<6?0:1,col=row?11-i:i,x=-2+(col-2.5)*2.4,z=row?.2:-3.2;WK.push([x,z,row?Math.PI:0]);}
  WK.push([7.8,-3.8,-Math.PI/2]);
  for(let i=0;i<11;i++)desk(WK[i][0],WK[i][1],WK[i][2],colors[i]??0x37474f,false);
  desk(WK[11][0],WK[11][1],WK[11][2],colors[11]??0x1d3557,true);
  return {WK,POS,SC};
 }

 function createAvatar({bodyColor,skinColor=0xe0ac7b,hairColor=0x1b1b1b,scale=1,pose="standing",hairStyle=0}={}){
  const group=new THREE.Group();group.scale.setScalar(scale);
  const hip=new THREE.Group();hip.position.y=.52;group.add(hip);
  const fabric=material(bodyColor,{roughness:.9});
  const fabricShade=material(new THREE.Color(bodyColor).multiplyScalar(.76),{roughness:.96});
  const detail=material(0x26343c,{roughness:.82});
  // One reusable, subtle skin microtexture keeps the 12 office characters inexpensive to render.
  if(!sharedSkinDetailTexture&&typeof document!=="undefined"){
   const canvas=document.createElement("canvas");canvas.width=128;canvas.height=128;
   const ctx=canvas.getContext("2d"),pixels=ctx.createImageData(128,128);
   let seed=173;
   for(let i=0;i<pixels.data.length;i+=4){
    seed=(seed*1664525+1013904223)>>>0;
    const grain=218+((seed>>>24)%25);
    pixels.data[i]=grain;pixels.data[i+1]=grain;pixels.data[i+2]=grain;pixels.data[i+3]=255;
   }
   ctx.putImageData(pixels,0,0);
   sharedSkinDetailTexture=new THREE.CanvasTexture(canvas);
   sharedSkinDetailTexture.encoding=THREE.sRGBEncoding;
   sharedSkinDetailTexture.wrapS=sharedSkinDetailTexture.wrapT=THREE.RepeatWrapping;
   sharedSkinDetailTexture.repeat.set(2,2);
  }
  const skin=material(skinColor,{map:sharedSkinDetailTexture,bumpMap:sharedSkinDetailTexture,bumpScale:.012,roughness:.88});
  const skinShade=material(new THREE.Color(skinColor).multiplyScalar(.82),{roughness:.92});
  const skinHighlight=material(new THREE.Color(skinColor).lerp(new THREE.Color(0xffffff),.1),{roughness:.84});
  const hairMat=material(hairColor,{roughness:.94});
  const hairHighlight=material(new THREE.Color(hairColor).lerp(new THREE.Color(0xffffff),.13),{roughness:.9});
  const trouser=material(0x34434d,{roughness:.95});
  const shoe=material(0x202a30,{roughness:.76});
  const sole=material(0x11191e,{roughness:.98});
  const sphere=(parent,mat,x,y,z,sx,sy,sz,segments=24)=>{
   const mesh=new THREE.Mesh(new THREE.SphereGeometry(1,segments,Math.max(16,Math.floor(segments*.72))),mat);
   mesh.position.set(x,y,z);mesh.scale.set(sx,sy,sz);mesh.castShadow=true;mesh.receiveShadow=true;parent.add(mesh);return mesh;
  };
  const cylinder=(parent,mat,rt,rb,height,x,y,z,segments=18)=>{
   const mesh=new THREE.Mesh(new THREE.CylinderGeometry(rt,rb,height,segments),mat);
   mesh.position.set(x,y,z);mesh.castShadow=true;mesh.receiveShadow=true;parent.add(mesh);return mesh;
  };
  // Trouser legs, knees and footwear with a separate sole profile.
  const legs=[];
  [-.175,.175].forEach(x=>{
   const upper=new THREE.Group();upper.position.set(x,.52,0);group.add(upper);
   cylinder(upper,trouser,.115,.13,.58,0,-.18,0,20);
   sphere(upper,trouser,0,-.4,0,.12,.14,.13);
   const lower=new THREE.Group();lower.position.set(0,-.4,0);upper.add(lower);
   cylinder(lower,trouser,.105,.09,.4,0,-.17,0,18);
   sphere(lower,shoe,0,-.045,.105,.145,.085,.25);
   sphere(lower,sole,0,-.10,.11,.145,.035,.245);
   legs.push({upper,lower,restUpper:0,restLower:0});
  });
  const seated=pose==="seated";
  if(seated){hip.position.y=.42;legs.forEach(leg=>{leg.restUpper=-1.02;leg.restLower=1.08;leg.upper.rotation.x=leg.restUpper;leg.lower.rotation.x=leg.restLower;});}
  // Tailored torso with shoulder volume, collar, placket and pocket stitching.
  sphere(hip,fabric,0,.63,0,.405,.465,.26,32);
  sphere(hip,fabricShade,0,.29,0,.29,.17,.205);
  sphere(hip,skin,0,1.095,0,.115,.16,.12);
  sphere(hip,fabric,.0,1.045,0,.29,.17,.22);
  sphere(hip,fabric,-.31,.99,0,.16,.19,.19);
  sphere(hip,fabric,.31,.99,0,.16,.19,.19);
  const collarLeft=new THREE.Mesh(new THREE.ConeGeometry(.105,.18,4),fabricShade);collarLeft.position.set(-.09,1.02,.205);collarLeft.rotation.z=.18;hip.add(collarLeft);
  const collarRight=new THREE.Mesh(new THREE.ConeGeometry(.105,.18,4),fabricShade);collarRight.position.set(.09,1.02,.205);collarRight.rotation.z=-.18;hip.add(collarRight);
  cylinder(hip,detail,.018,.018,.34,0,.68,.238,8);
  for(let y=.78;y<.96;y+=.09)sphere(hip,skinHighlight,0,y,.247,.012,.012,.008,10);
  sphere(hip,fabricShade,.22,.77,.226,.085,.105,.018,16);
  // Natural head silhouette: jaw, cheek volume, temples and a softly rounded chin.
  sphere(hip,skin,0,1.445,0,.355,.43,.325,40);
  sphere(hip,skinShade,0,1.205,.075,.235,.14,.22,24);
  sphere(hip,skinHighlight,-.17,1.39,.17,.105,.085,.075,20);
  sphere(hip,skinHighlight,.17,1.39,.17,.105,.085,.075,20);
  [-.305,.305].forEach(x=>{
   sphere(hip,skin,x,1.43,0,.065,.105,.075,20);
   sphere(hip,skinShade,x,1.43,.057,.027,.064,.018,14);
   sphere(hip,skinShade,x,1.43,.076,.012,.04,.008,10);
  });
  // Nose bridge, rounded tip and nostril shadows add readable facial depth.
  sphere(hip,skinHighlight,0,1.405,.263,.035,.105,.045,20);
  sphere(hip,skin,0,1.355,.303,.052,.045,.052,18);
  [-.035,.035].forEach(x=>sphere(hip,skinShade,x,1.337,.329,.014,.009,.008,10));
  const eyeWhite=material(0xf5f4ee,{roughness:.48});
  const eyeDark=material(0x211c1a,{roughness:.4});
  const iris=material(0x604b3d,{roughness:.42});
  const eyelid=material(new THREE.Color(skinColor).multiplyScalar(.91),{roughness:.9});
  [-.112,.112].forEach(x=>{
   sphere(hip,skinShade,x,1.475,.34,.074,.061,.032,18);
   sphere(hip,eyeWhite,x,1.475,.36,.074,.056,.034,20);
   sphere(hip,iris,x,1.475,.39,.039,.043,.019,16);
   sphere(hip,eyeDark,x,1.475,.405,.019,.031,.01,14);
   sphere(hip,material(0xffffff,{roughness:.24}),x-.008,1.49,.406,.008,.01,.005,10);
   sphere(hip,eyelid,x,1.515,.36,.061,.012,.019,14);
   sphere(hip,eyelid,x,1.434,.36,.055,.009,.014,14);
   const brow=cylinder(hip,hairMat,.018,.018,.105,x,1.555,.35,8);brow.rotation.z=Math.PI/2;
  });
  // Upper/lower lip, subtle smile line and dimples.
  sphere(hip,material(0x965e58,{roughness:.86}),0,1.285,.36,.066,.014,.019,18);
  sphere(hip,material(0xb87570,{roughness:.88}),0,1.27,.36,.058,.012,.016,18);
  [-.072,.072].forEach(x=>sphere(hip,skinShade,x,1.292,.35,.012,.009,.008,10));
  // Layered scalp, side locks and curved strand highlights instead of a single helmet-like cap.
  const cap=new THREE.Mesh(new THREE.SphereGeometry(.37,36,28,0,Math.PI*2,0,Math.PI*.53),hairMat);cap.position.set(0,1.535,-.012);cap.castShadow=true;hip.add(cap);
  sphere(hip,hairMat,-.295,1.43,-.015,.082,.2,.12,20);
  sphere(hip,hairMat,.295,1.43,-.015,.082,.2,.12,20);
  sphere(hip,hairMat,0,1.27,-.12,.22,.11,.16,20);
  [-.16,-.055,.055,.16].forEach((x,i)=>{const lock=sphere(hip,i%2?hairHighlight:hairMat,x,1.685-(i%2)*.025,.205,.075,.105,.105,18);lock.rotation.z=(i-1.5)*-.12});
  for(let i=0;i<5;i++){
   const x=-.19+i*.095;
   const curve=new THREE.CatmullRomCurve3([new THREE.Vector3(x,1.68,.12),new THREE.Vector3(x+.025,1.73,.16),new THREE.Vector3(x+.055,1.69,.22)]);
   const strand=new THREE.Mesh(new THREE.TubeGeometry(curve,7,.009,5,false),hairHighlight);
   strand.castShadow=true;hip.add(strand);
  }
  // Lightweight hairstyle variants make the team visually distinct without external model downloads.
  const hairVariant=((Math.trunc(hairStyle)%5)+5)%5;
  if(hairVariant===1){
   sphere(hip,hairMat,0,1.66,.19,.29,.12,.17,20);
   sphere(hip,hairHighlight,-.12,1.69,.22,.11,.035,.025,16);
  }else if(hairVariant===2){
   [-1,1].forEach(side=>sphere(hip,hairMat,side*.3,1.28,-.015,.09,.3,.12,20));
  }else if(hairVariant===3){
   sphere(hip,hairMat,0,1.78,-.16,.17,.17,.18,20);
   sphere(hip,hairMat,0,1.65,.18,.3,.11,.13,20);
  }else if(hairVariant===4){
   [-2,-1,0,1,2].forEach(k=>sphere(hip,k%2?hairHighlight:hairMat,k*.105,1.69,.12,.105,.095,.11,16));
   [-1,1].forEach(side=>sphere(hip,hairMat,side*.31,1.37,-.01,.085,.2,.12,18));
  }
  // Pivoted upper arms, elbow joints and independently articulated forearms/hands.
  const arms=[],forearms=[];
  [-.405,.405].forEach((x,index)=>{
   const arm=new THREE.Group();arm.position.set(x,1.0,0);hip.add(arm);
   sphere(arm,fabric,0,-.075,0,.145,.17,.15,20);
   cylinder(arm,fabric,.105,.09,.38,0,-.27,0,20);
   sphere(arm,skin,0,-.48,0,.095,.095,.095,18);
   const forearm=new THREE.Group();forearm.position.set(0,-.48,0);arm.add(forearm);
   cylinder(forearm,fabric,.088,.073,.34,0,-.17,.015,18);
   sphere(forearm,skin,0,-.37,.025,.07,.055,.065,16);
   sphere(forearm,skin,0,-.43,.045,.085,.105,.075,18);
   sphere(forearm,skinShade,0,-.48,.087,.052,.035,.018,12);
   [-.052,-.018,.018,.052].forEach((fx,j)=>{
    const finger=cylinder(forearm,skin,.012,.011,.085,fx,-.51,.075,8);
    finger.rotation.z=(j-1.5)*-.045;
   });
   sphere(forearm,skin,index===0?.09:-.09,-.43,.02,.045,.065,.05,14);
   arms.push(arm);forearms.push(forearm);
  });
  if(seated)arms.forEach(arm=>{arm.rotation.x=-.68});
  return {group,hip,arms,forearms,legs,pose};
 }

 // New Albiruni Human V3: sculpted, proportion-led character meshes.
 // Kept independent from the legacy avatar builder so both public and CEO views can migrate together.
 function createHumanCharacterV3({bodyColor=0x536b78,skinColor=0xc98f70,hairColor=0x211b19,scale=1,pose="standing",hairStyle=0,gender="neutral"}={}){
  const group=new THREE.Group();group.scale.setScalar(scale);
  const hip=new THREE.Group();hip.position.y=pose==="seated"?.42:.52;group.add(hip);
  // Gender is an optional silhouette hint, not an identity classifier. Neutral remains the default.
  const bodyShape=gender==="female"?{shoulders:.94,waist:.88,hips:1.08}:gender==="male"?{shoulders:1.07,waist:1.0,hips:.98}:{shoulders:1,waist:1,hips:1};
  const shoulderSpan=.39*bodyShape.shoulders;
  const mat=(color,roughness=.82,metalness=0)=>new THREE.MeshStandardMaterial({color,roughness,metalness});
  const cloth=mat(bodyColor,.92),clothDark=mat(new THREE.Color(bodyColor).multiplyScalar(.72),.96);
  const skin=mat(skinColor,.9),skinLight=mat(new THREE.Color(skinColor).lerp(new THREE.Color(0xffffff),.13),.86);
  const skinShadow=mat(new THREE.Color(skinColor).multiplyScalar(.78),.94),hair=mat(hairColor,.94);
  const hairSheen=mat(new THREE.Color(hairColor).lerp(new THREE.Color(0xffffff),.16),.88);
  const trouser=mat(0x34434b,.95),shoe=mat(0x202a30,.76),sole=mat(0x10171c,.96);
  const white=mat(0xf5f2eb,.48),iris=mat(0x60483b,.42),pupil=mat(0x171412,.35),lip=mat(0x925c55,.86);
  const add=(parent,geo,material,x=0,y=0,z=0)=>{const m=new THREE.Mesh(geo,material);m.position.set(x,y,z);m.castShadow=true;m.receiveShadow=true;parent.add(m);return m;};
  const ell=(parent,material,x,y,z,sx,sy,sz,seg=28)=>{const m=add(parent,new THREE.SphereGeometry(1,seg,Math.max(16,Math.floor(seg*.7))),material,x,y,z);m.scale.set(sx,sy,sz);return m;};
  const lathe=(parent,material,profile,x,y,z,segments=24)=>add(parent,new THREE.LatheGeometry(profile.map(p=>new THREE.Vector2(p[0],p[1])),segments),material,x,y,z);
  const limbProfile=[[0,0],[.075,.015],[.105,.08],[.12,.22],[.115,.36],[.09,.48],[.075,.53],[0,.54]];
  const legs=[];
  [-1,1].forEach(side=>{
   const upper=new THREE.Group();upper.position.set(side*.17,.51,0);group.add(upper);
   lathe(upper,trouser,limbProfile.map(([r,y])=>[r*(1.08-y*.4),y]),0,-.18,0,22);
   ell(upper,trouser,0,-.52,0,.105,.11,.11,20);
   const lower=new THREE.Group();lower.position.set(0,-.4,0);upper.add(lower);
   lathe(lower,trouser,[[0,0],[.075,.02],[.09,.12],[.09,.28],[.075,.42],[.06,.48],[0,.49]],0,-.17,0,22);
   const foot=new THREE.Group();foot.position.set(0,-.17,0);lower.add(foot);
   ell(foot,shoe,0,.125,.09,.125,.075,.23,24);ell(foot,sole,0,.07,.105,.13,.027,.235,20);
   legs.push({upper,lower,foot,restUpper:0,restLower:0});
  });
  if(pose==="seated")legs.forEach(l=>{l.restUpper=-1.03;l.restLower=1.1;l.upper.rotation.x=l.restUpper;l.lower.rotation.x=l.restLower;});
  // Tailored torso built as a continuous lathed silhouette with shaped shoulder and waist transitions.
  const torsoProfile=[[0,.12],[.22,.14],[.29,.24],[.34,.43],[.39,.72],[.37,.91],[.29,1.04],[.18,1.08],[0,1.08]].map(([radius,y])=>[radius*(y<.3?bodyShape.hips:y<.55?bodyShape.waist:y>.68?bodyShape.shoulders:1),y]);
  const torso=lathe(hip,cloth,torsoProfile,0,.25,0,36);
  ell(hip,clothDark,0,.34,0,.29*bodyShape.hips,.14,.23,28);
  // Collar, shirt opening, buttons and subtle seams.
  ell(hip,skin,0,1.35,0,.105,.13,.105,22);
  const collarL=add(hip,new THREE.ConeGeometry(.095,.17,4),clothDark,-.085,1.13,.19);collarL.rotation.z=.2;
  const collarR=add(hip,new THREE.ConeGeometry(.095,.17,4),clothDark,.085,1.13,.19);collarR.rotation.z=-.2;
  const placket=add(hip,new THREE.BoxGeometry(.018,.31,.012),clothDark,0,.83,.355);
  for(let y=.72;y<.99;y+=.09)ell(hip,skinLight,0,y,.366,.009,.009,.006,10);
  ell(hip,clothDark,.23,.81,.315,.075,.1,.018,18);
  // Head and jaw: oval cranium, lower jaw and chin use separate shaded volumes.
  ell(hip,skin,0,1.58,0,.295,.355,.27,40);
  ell(hip,skinShadow,0,1.39,.055,.205,.13,.205,28);
  ell(hip,skinLight,0,1.32,.205,.105,.055,.075,20);
  // Ear rims and inner folds complete the head side profile.
  [-1,1].forEach(side=>{
   ell(hip,skin,side*.285,1.55,.005,.064,.092,.052,22);
   ell(hip,skinShadow,side*.302,1.55,.047,.026,.052,.018,16);
   ell(hip,skinLight,side*.298,1.585,.052,.012,.022,.009,12);
  });
  // Cheeks, bridge, nose tip and nostrils.
  [-1,1].forEach(side=>{
   ell(hip,skinLight,side*.145,1.49,.19,.085,.07,.055,20);
   ell(hip,skinShadow,side*.065,1.405,.215,.036,.022,.018,14);
  });
  ell(hip,skinLight,0,1.51,.255,.027,.09,.04,18);ell(hip,skin,0,1.46,.284,.043,.035,.045,18);
  [-.028,.028].forEach(x=>ell(hip,skinShadow,x,1.445,.31,.009,.006,.006,10));
  // Eye components are exposed for subtle, synchronized blink animation.
  const eyes=[];
  [-.102,.102].forEach(x=>{
   ell(hip,skinShadow,x,1.61,.245,.066,.052,.026,18);
   const sclera=ell(hip,white,x,1.61,.263,.055,.038,.02,20);
   const irisMesh=ell(hip,iris,x,1.61,.282,.027,.031,.012,16);
   const pupilMesh=ell(hip,pupil,x,1.61,.292,.013,.022,.008,14);
   const upperLid=add(hip,new THREE.SphereGeometry(1,20,12,0,Math.PI,0,Math.PI*.52),skin,x,1.61,.277);upperLid.scale.set(.058,.001,.015);
   const lowerLid=add(hip,new THREE.SphereGeometry(1,20,12,0,Math.PI,Math.PI*.48,Math.PI*.52),skin,x,1.61,.277);lowerLid.scale.set(.058,.001,.014);
   eyes.push({sclera,iris:irisMesh,pupil:pupilMesh,upperLid,lowerLid});
   ell(hip,skinLight,x,1.65,.265,.058,.009,.012,14);
   const brow=add(hip,new THREE.BoxGeometry(.018,.075,.018),hair,x,1.69,.254);brow.rotation.z=x<0?-.13:.13;
  });
  // Separate upper and lower lip volumes plus a soft chin transition.
  ell(hip,skinShadow,0,1.385,.247,.061,.012,.012,18);
  ell(hip,lip,0,1.372,.258,.052,.012,.014,18);
  ell(hip,skinLight,0,1.345,.238,.045,.008,.008,16);
  // Scalp cap and individual swept locks; hairstyle variants alter silhouette.
  const cap=add(hip,new THREE.SphereGeometry(1,36,24,0,Math.PI*2,0,Math.PI*.53),hair,0,1.68,-.012);cap.scale.set(.305,.34,.28);
  if(hairStyle%5===0){ell(hip,hair,0,1.79,.08,.25,.11,.19,24);}
  if(hairStyle%5===1){ell(hip,hair,0,1.67,.19,.28,.12,.12,24);[-1,1].forEach(s=>ell(hip,hair,s*.29,1.48,0,.055,.18,.09,18));}
  if(hairStyle%5===2){[-1,1].forEach(s=>ell(hip,hair,s*.29,1.45,-.01,.07,.22,.1,20));ell(hip,hair,0,1.8,-.13,.16,.13,.16,20);}
  if(hairStyle%5===3){ell(hip,hair,0,1.82,-.12,.17,.16,.16,20);ell(hip,hair,0,1.7,.17,.27,.1,.12,20);}
  for(let i=0;i<7;i++){const x=-.21+i*.07;const curve=new THREE.CatmullRomCurve3([new THREE.Vector3(x,1.77,.08),new THREE.Vector3(x+.025,1.83,.14),new THREE.Vector3(x+.045,1.77,.22)]);add(hip,new THREE.TubeGeometry(curve,8,.006,5,false),hairSheen);}
  // Shoulder caps, upper arms and articulated forearms.
  const arms=[],forearms=[];
  [-1,1].forEach(side=>{
   const arm=new THREE.Group();arm.position.set(side*shoulderSpan,1.04,0);hip.add(arm);
   ell(arm,cloth,0,-.07,0,.135,.16,.14,22);
   lathe(arm,cloth,[[0,0],[.075,.02],[.105,.13],[.115,.29],[.09,.43],[.065,.48],[0,.48]],0,-.5,0,22);
   ell(arm,skin,0,-.5,0,.075,.075,.075,18);
   const fore=new THREE.Group();fore.position.set(0,-.5,0);arm.add(fore);
   lathe(fore,cloth,[[0,0],[.06,.02],[.085,.13],[.09,.26],[.07,.38],[.055,.42],[0,.42]],0,-.4,0,22);
   ell(fore,clothDark,0,-.395,.012,.078,.035,.075,18);
    // Palm, four separated fingers and a shaped thumb replace the former fingertip dots.
    ell(fore,skin,0,-.485,.035,.078,.09,.052,22);
    for(let f=0;f<4;f++){
     const fx=(-1.5+f)*.034, length=[.052,.064,.061,.049][f];
     ell(fore,skin,fx,-.555,.055,.014,length,.016,16);
     ell(fore,skinLight,fx,-.555-length*.72,.068,.008,.012,.004,12);
    }
    const thumb=ell(fore,skin,.083,-.49,.035,.021,.058,.022,18);thumb.rotation.z=-.55;
   // Finger geometry is defined above as individual tapered forms.
   arms.push(arm);forearms.push(fore);
  });
  if(pose==="seated")arms.forEach(a=>{a.rotation.x=-.68;});
  return {group,hip,torso,arms,forearms,legs,eyes,pose,characterVersion:"albiruni-human-v3"};
 }
 async function loadAvatarModel({url,loader,height=3,position=[0,0,0],rotationY=0}={}){
  if(typeof url!=="string"||!url.trim())throw new TypeError("A GLB/GLTF avatar URL is required");
  if(!loader||typeof loader.load!=="function")throw new TypeError("A compatible GLTFLoader instance is required");
  if(!Number.isFinite(height)||height<=0)throw new RangeError("Avatar height must be a positive number");
  const gltf=await new Promise((resolve,reject)=>loader.load(url,resolve,undefined,reject));
  if(!gltf||!gltf.scene)throw new Error("The GLB/GLTF file does not contain a scene");
  const model=gltf.scene;
  model.traverse(node=>{
   if(!node.isMesh)return;
   node.castShadow=true;node.receiveShadow=true;node.frustumCulled=true;
   const materials=Array.isArray(node.material)?node.material:[node.material];
   materials.filter(Boolean).forEach(material=>{
    if(material.map)material.map.encoding=THREE.sRGBEncoding;
    if(material.emissiveMap)material.emissiveMap.encoding=THREE.sRGBEncoding;
   });
  });
  const bounds=new THREE.Box3().setFromObject(model);
  const size=new THREE.Vector3(),center=new THREE.Vector3();
  bounds.getSize(size);bounds.getCenter(center);
  if(!Number.isFinite(size.y)||size.y<=0)throw new Error("The GLB/GLTF avatar has invalid dimensions");
  const scale=height/size.y;
  const group=new THREE.Group();
  model.scale.setScalar(scale);
  model.position.set(-center.x*scale,-bounds.min.y*scale,-center.z*scale);
  group.add(model);
  group.position.set(position[0]||0,position[1]||0,position[2]||0);
  group.rotation.y=Number.isFinite(rotationY)?rotationY:0;
  const mixer=gltf.animations?.length?new THREE.AnimationMixer(model):null;
  const clips=(gltf.animations||[]).map(clip=>({name:clip.name,duration:clip.duration}));
  const actions={};
  if(mixer)gltf.animations.forEach(clip=>{actions[clip.name]=mixer.clipAction(clip)});
  return {group,model,mixer,actions,clips,sourceUrl:url,normalizedHeight:height};
 }
 return {renderer,scene,camera,createAvatar,createHumanCharacterV3,buildOfficeEnvironment,buildWorkstations,loadAvatarModel};
}
