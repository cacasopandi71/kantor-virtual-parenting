/** Shared 3D renderer, camera, lighting and avatar primitives. No private dashboard data. */
export function createVirtualOfficeEngine({THREE,canvas,alpha=false,background=0xdcebf0,fog=true,shadows=false}={}){
 if(!THREE||!canvas)throw new TypeError("Three.js and a canvas are required");
 const renderer=new THREE.WebGLRenderer({canvas,antialias:true,alpha,powerPreference:"high-performance"});
 const mobileViewport=typeof globalThis.matchMedia==="function"&&globalThis.matchMedia("(max-width: 700px)").matches;
 renderer.setPixelRatio(Math.min(globalThis.devicePixelRatio||1,mobileViewport?1.35:1.65));
 renderer.outputEncoding=THREE.sRGBEncoding;
 renderer.toneMapping=THREE.ACESFilmicToneMapping;
 renderer.toneMappingExposure=1.12;
 renderer.physicallyCorrectLights=true;
 renderer.shadowMap.enabled=Boolean(shadows);
 if(shadows){renderer.shadowMap.type=THREE.PCFSoftShadowMap;}
 const scene=new THREE.Scene();if(background!==null)scene.background=new THREE.Color(background);
 if(fog&&background!==null)scene.fog=new THREE.Fog(background,42,92);
 const camera=new THREE.PerspectiveCamera(45,1,.1,180);
 scene.add(new THREE.HemisphereLight(0xf3f7ff,0x75695e,alpha ? 1.05 : 1.15));
 const sun=new THREE.DirectionalLight(0xfff1dc,alpha ? 1.15 : 1.65);
 sun.position.set(9,18,11);sun.castShadow=Boolean(shadows);
 if(shadows){sun.shadow.mapSize.set(1536,1536);sun.shadow.camera.near=.5;sun.shadow.camera.far=75;sun.shadow.camera.left=-28;sun.shadow.camera.right=28;sun.shadow.camera.top=28;sun.shadow.camera.bottom=-28;sun.shadow.bias=-.00018;sun.shadow.normalBias=.025;}
 scene.add(sun);
 const fill=new THREE.DirectionalLight(0xd8eaff,alpha ? .28 : .42);fill.position.set(-12,9,-8);scene.add(fill);
 const material=(color,options={})=>new THREE.MeshStandardMaterial({color,roughness:.78,...options});
 let sharedSkinDetailTexture=null;
 function buildOfficeEnvironment({THREE,scene,box,label,avatarCount=12}={}){
  if(!THREE||!scene||!box||!label)throw new TypeError("Scene, geometry and label adapters are required");
  const MX=-14,PR=[],IMAM=[],RS={};
  box(62,.3,52,0xa9cdd3,0,-.15,0);
  function tree(x,z){
   box(.34,1.35,.34,0x765038,x,.675,z);
   const trunkCap=new THREE.Mesh(new THREE.SphereGeometry(.22,12,10),new THREE.MeshStandardMaterial({color:0x8a6245,roughness:.96}));trunkCap.position.set(x,1.18,z);scene.add(trunkCap);
   const foliage=new THREE.MeshStandardMaterial({color:0x477e56,roughness:.94});
   [[0,1.95,0,1.05,.9,.95],[-.48,1.8,.08,.68,.68,.7],[.48,1.82,-.04,.72,.72,.72],[0,2.38,-.12,.72,.68,.72]].forEach(([dx,y,dz,sx,sy,sz])=>{
    const leaf=new THREE.Mesh(new THREE.SphereGeometry(1,18,14),foliage);leaf.position.set(x+dx,y,z+dz);leaf.scale.set(sx,sy,sz);leaf.castShadow=true;scene.add(leaf);
   });
  }
  [[-18,10],[18.5,10],[9,-10],[-10.5,11.5]].forEach(p=>tree(p[0],p[1]));
// Six compact department suites form two adjacent wings along the central atrium.
  // Gedung tiga lantai: lantai dasar untuk publik, lantai dua untuk operasional,
  // dan lantai tiga untuk CEO serta penerimaan tamu bisnis.
  const suites=[
   {name:"Riset & Editorial",x:-15.5,z:-5.5,color:0xc8c0b2,code:"02",floorY:6},
   {name:"Studio Visual & Audio",x:-15.5,z:3.5,color:0xd8c4b4,code:"03",floorY:6},
   {name:"Quality & Lisensi",x:15.5,z:-14.5,color:0xb9cbd2,code:"04",floorY:6},
   {name:"Editing & Arsip",x:15.5,z:-5.5,color:0xc9cbb8,code:"05",floorY:6},
   {name:"Publikasi & Analitik",x:10.5,z:3.5,color:0xd8cbb7,code:"06",floorY:6},
   {name:"Kantor CEO",x:-15.5,z:-14.5,color:0xb8c9c1,code:"CEO",floorY:12}
  ];
  suites.forEach(r=>{
   const y=r.floorY;
   // Larger 10.8 x 8.8 m suites keep workstations comfortable without wasting floor area.
   const roomWidth=10.8,roomDepth=8.8;
   box(roomWidth,.045,roomDepth,r.color,r.x,y+.035,r.z);
   box(4.3,.16,.18,0xf4f2e9,r.x-3.25,y+.08,r.z-4.3);box(4.3,.16,.18,0xf4f2e9,r.x+3.25,y+.08,r.z-4.3);box(roomWidth,.16,.18,0xf4f2e9,r.x,y+.08,r.z+4.3);
   box(.18,.16,roomDepth,0xf4f2e9,r.x-5.3,y+.08,r.z);box(.18,.16,roomDepth,0xf4f2e9,r.x+5.3,y+.08,r.z);
   const glassMat=new THREE.MeshStandardMaterial({color:0xc5dfe2,transparent:true,opacity:.27,depthWrite:false,roughness:.2,metalness:.08});
   [[r.x-3.25,r.z-4.22,4.3,.06],[r.x+3.25,r.z-4.22,4.3,.06]].forEach(([x,z,w,d])=>{const pane=new THREE.Mesh(new THREE.BoxGeometry(w,2.65,d),glassMat);pane.position.set(x,y+1.48,z);scene.add(pane)});
   // Bukaan fasad depan ditutup partisi kaca; akses utama diarahkan ke atrium.
   box(2.2,.16,.18,0xf4f2e9,r.x,y+.08,r.z-4.3);
   const frontPane=new THREE.Mesh(new THREE.BoxGeometry(2.2,2.65,.06),glassMat);frontPane.position.set(r.x,y+1.48,r.z-4.22);scene.add(frontPane);
   const rearPane=new THREE.Mesh(new THREE.BoxGeometry(roomWidth,2.65,.06),glassMat);rearPane.position.set(r.x,y+1.48,r.z+4.22);scene.add(rearPane);
   // Pintu suite menghadap atrium, bukan celah sempit antarruang.
   const innerSide=r.x<0?1:-1,doorX=r.x+innerSide*5.22,doorZ=r.z,outerX=r.x-innerSide*5.22;
   const outerPane=new THREE.Mesh(new THREE.BoxGeometry(.06,2.65,8.4),glassMat);outerPane.position.set(outerX,y+1.48,r.z);scene.add(outerPane);
   [[r.z-2.75,3.3],[r.z+2.75,3.3]].forEach(([z,d])=>{const pane=new THREE.Mesh(new THREE.BoxGeometry(.06,2.65,d),glassMat);pane.position.set(doorX,y+1.48,z);scene.add(pane)});
   box(.12,.16,2.2,0x82969e,doorX,y+2.77,doorZ);
   [-1,1].forEach(side=>box(.12,2.65,.12,0x82969e,doorX,y+1.48,doorZ+side*1.1));
   const suiteDoor=new THREE.Mesh(new THREE.BoxGeometry(.065,2.28,2.02),glassMat);suiteDoor.position.set(doorX-innerSide*.12,y+1.14,doorZ);scene.add(suiteDoor);
   box(.045,.25,.06,0x82969e,doorX-innerSide*.18,y+1.12,doorZ+.72);
   box(roomWidth,.12,.16,0xf4f2e9,r.x,y+2.85,r.z-4.3);box(roomWidth,.12,.16,0xf4f2e9,r.x,y+2.85,r.z+4.3);box(.16,.12,roomDepth,0xf4f2e9,r.x-5.3,y+2.85,r.z);box(.16,.12,roomDepth,0xf4f2e9,r.x+5.3,y+2.85,r.z);
   box(.28,.035,2.2,0x82969e,doorX-innerSide*.1,y+.07,doorZ);
   label(r.code+" · "+r.name,null,r.x,y+3.65,r.z-3.45,3.25);
   if(r.code==="CEO"){
    // Area CEO terpisah dari ruang penerimaan tamu/rekan bisnis.
    box(2.7,.12,1.15,0x8d6e63,r.x,y+.9,r.z+1.9);
    box(2.3,.08,.85,0xd7ccc8,r.x,y+1.55,r.z+1.9);
    label("Ruang Kerja CEO",null,r.x,y+3.1,r.z+2.9,2.3);
    box(2.6,.1,1.1,0x6d4c41,r.x+2.3,y+.55,r.z-1.9);
    box(.65,.55,.65,0x8d6e63,r.x+1.3,y+.3,r.z-1.9);
    box(.65,.55,.65,0x8d6e63,r.x+3.3,y+.3,r.z-1.9);
    label("Tamu & Rekan Bisnis",null,r.x+2.3,y+2.8,r.z-1.1,2.5);
    // Partisi kaca memisahkan ruang kerja CEO dari lounge penerimaan tamu.
    const innerGlass=new THREE.Mesh(new THREE.BoxGeometry(.07,2.35,5.8),glassMat);innerGlass.position.set(r.x+0.9,y+1.35,r.z-.4);scene.add(innerGlass);
    box(.12,2.45,.12,0x82969e,r.x+.9,y+1.22,r.z-3.3);box(.12,2.45,.12,0x82969e,r.x+.9,y+1.22,r.z+2.5);
    box(.12,.12,1.15,0x82969e,r.x+.9,y+2.44,r.z-.4);
   }else{
    box(1.25,.08,.75,0x987653,r.x,y+.78,r.z+2.35);
    box(.12,.72,.12,0x6e5945,r.x-.48,y+.38,r.z+2.35);box(.12,.72,.12,0x6e5945,r.x+.48,y+.38,r.z+2.35);
   }
  });
  // Struktur gedung: pelat lantai tersegmentasi membentuk atrium tengah terbuka.
  // Void 9 x 11 m menjaga pandangan antarlantai dan menghadirkan cahaya alami.
  // Floor plates preserve two continuous vertical voids: central atrium and stairwell.
  // The stairwell is cut through the north-east slab from ground to rooftop.
  function atriumFloor(y){
   const floorColor=0xd7d8d0;
   box(52,.42,16.5,floorColor,0,y,-13.75);
   box(44.2,.42,16.5,floorColor,-3.9,y,13.75);
   box(4.2,.42,16.5,floorColor,23.9,y,13.75);
   box(3.6,.42,2.6,floorColor,20,y,6.8);
   box(3.6,.42,5.1,floorColor,20,y,19.45);
   box(21.5,.42,11,floorColor,-15.25,y,0);
   box(21.5,.42,11,floorColor,15.25,y,0);
  }
  atriumFloor(5.72);atriumFloor(11.72);
  // Guardrails are continuous, transparent and set back from the atrium edge.
  const atriumGlass=new THREE.MeshStandardMaterial({color:0xb9dce5,transparent:true,opacity:.38,depthWrite:false,roughness:.2,metalness:.12});
  function atriumBalustrade(floorY){
   const railY=floorY+.735,capY=floorY+1.29;
   [[0,-5.5,9,.07],[0,5.5,9,.07],[-4.5,0,.07,11],[4.5,0,.07,11]].forEach(([x,z,w,d])=>{
    const panel=new THREE.Mesh(new THREE.BoxGeometry(w,1.05,d),atriumGlass);panel.position.set(x,railY,z);scene.add(panel);
    box(w,.055,d,0x82969e,x,capY,z);
   });
  }
  atriumBalustrade(5.72);atriumBalustrade(11.72);
  // A planted focal point anchors the ground-floor atrium without blocking circulation.
  box(2.8,.38,2.8,0x92765b,0,.19,0);
  box(2.55,.08,2.55,0x405f3d,0,.42,0);
  const atriumTrunk=new THREE.Mesh(new THREE.CylinderGeometry(.16,.23,2.45,10),new THREE.MeshStandardMaterial({color:0x765038,roughness:.95}));
  atriumTrunk.position.set(0,1.72,0);scene.add(atriumTrunk);
  const atriumCanopy=new THREE.Mesh(new THREE.SphereGeometry(1.55,16,12),new THREE.MeshStandardMaterial({color:0x4c8754,roughness:.95}));
  atriumCanopy.position.set(0,3.35,0);atriumCanopy.scale.set(1.05,1,.95);scene.add(atriumCanopy);
  const facade=new THREE.MeshStandardMaterial({color:0xb8d4da,transparent:true,opacity:.16,depthWrite:false,roughness:.22,metalness:.12});
  [-25.5,25.5].forEach(x=>[-21.5,21.5].forEach(z=>box(.48,15.5,.48,0x87999d,x,7.75,z)));
  [-25.5,25.5].forEach(x=>{const wall=new THREE.Mesh(new THREE.BoxGeometry(.12,15.1,42),facade);wall.position.set(x,7.75,0);scene.add(wall)});
  const rearFacade=new THREE.Mesh(new THREE.BoxGeometry(51,15.1,.12),facade);rearFacade.position.set(0,7.75,-21.5);scene.add(rearFacade);
  [[-25.5,-1.8],[1.8,25.5]].forEach(([a,b])=>{const wall=new THREE.Mesh(new THREE.BoxGeometry(b-a,15.1,.12),facade);wall.position.set((a+b)/2,7.75,21.5);scene.add(wall)});
  // Main entrance: a clear double-glass door and weather canopy, aligned to reception.
  [-1.72,1.72].forEach(x=>box(.12,2.55,.16,0x87999d,x,1.275,21.5));box(3.56,.14,.16,0x87999d,0,2.62,21.5);
  [-.82,.82].forEach(x=>{const leaf=new THREE.Mesh(new THREE.BoxGeometry(1.58,2.28,.07),new THREE.MeshStandardMaterial({color:0xb8dce7,transparent:true,opacity:.48,roughness:.18,metalness:.1}));leaf.position.set(x,1.14,21.5);scene.add(leaf);box(.045,.3,.06,0x87999d,x+(x<0?.55:-.55),1.15,21.43)});
  box(6,.22,2.1,0x8a9b98,0,3.15,22.3);box(5.7,.08,1.9,0xd7d0c2,0,3.29,22.3);label("ENTRANCE · LOBI UTAMA",null,0,4.05,22.6,3.0);
  [5.95,11.95].forEach(y=>{box(51,.12,.18,0x8ea4a8,0,y,-21.3);box(51,.12,.18,0x8ea4a8,0,y,21.3)});
  // Lift shaft and visible door openings at every floor.
  box(3.2,15.3,3.2,0x8b9da1,22,7.65,-17.5);
  [1.2,7.2,13.2,19.2].forEach(y=>{box(.12,2.35,1.35,0x536b70,20.35,y,-17.5);box(.08,2.1,.08,0xc5d4d5,20.28,y,-17.5)});
  // Tangga U tiga tingkat: setiap lantai terhubung dengan bordes dan dua flight berlawanan arah.
  // Void 3.6 x 8.8 m menerus di atas tangga; tidak ada pelat lantai yang menutup ruang kepala.
  const stairX=[19.1,20.9],stairWidth=1.3,stairZ0=16.2,stairZ1=9.06,stairRise=.34,stairRun=.42;
  const stairFlights=[
   {base:0,x:stairX[0],start:stairZ0,dir:-1,landingZ:stairZ1},
   {base:6,x:stairX[1],start:stairZ1,dir:1,landingZ:stairZ0},
   {base:12,x:stairX[0],start:stairZ0,dir:-1,landingZ:stairZ1}
  ];
  stairFlights.forEach(flight=>{
   for(let n=0;n<18;n++){
    const y=flight.base+n*stairRise,z=flight.start+n*stairRun*flight.dir;
    box(stairWidth,.18,.52,0xb9c2bf,flight.x,y+.09,z);
    if(n%3===0)[-1,1].forEach(side=>box(.07,.78,.07,0x82969e,flight.x+side*(stairWidth/2-.06),y+.58,z));
   }
   [-1,1].forEach(side=>{
    const rail=new THREE.Mesh(new THREE.BoxGeometry(.07,.08,Math.hypot(7.14,5.78)),new THREE.MeshStandardMaterial({color:0x82969e,metalness:.42,roughness:.36}));
    rail.position.set(flight.x+side*(stairWidth/2-.06),flight.base+3.18,(flight.start+flight.landingZ)/2);
    rail.rotation.x=flight.dir<0?.68:-.68;scene.add(rail);
   });
  });
  // Intermediate landings align exactly with finished floor elevations.
  [[6,stairZ1],[12,stairZ0],[18,stairZ1]].forEach(([y,z])=>box(3.4,.2,1.4,0x87999d,20,y-.1,z));
  // Guardrails repeat at every upper floor; each level keeps its landing entrance open.
  const stairRail=new THREE.MeshStandardMaterial({color:0xb9dce5,transparent:true,opacity:.42,depthWrite:false,roughness:.2,metalness:.12});
  const stairRailCap=new THREE.MeshStandardMaterial({color:0x82969e,metalness:.35,roughness:.4});
  function stairGuard(w,h,d,x,y,z){
   const panel=new THREE.Mesh(new THREE.BoxGeometry(w,h,d),stairRail);panel.position.set(x,y,z);scene.add(panel);
   const cap=new THREE.Mesh(new THREE.BoxGeometry(w,.06,d),stairRailCap);cap.position.set(x,y+h/2+.03,z);scene.add(cap);
  }
  [6,12,18].forEach(y=>{
   stairGuard(.08,1.05,8.8,18.2,y+.72,12);
   stairGuard(.08,1.05,8.8,21.8,y+.72,12);
  });
  stairGuard(3.6,1.05,.08,20,6.72,16.9);
  stairGuard(3.6,1.05,.08,20,12.72,8.1);
  stairGuard(3.6,1.05,.08,20,18.72,16.9);
  // Rooftop lantai 4: area terbuka tanpa atap, kolam renang dan taman bunga.
  const roofY=18;
  // Rooftop deck follows the same atrium void so the garden remains open to the sky.
  atriumFloor(roofY-.28);
  const roofDeckMaterial=new THREE.MeshStandardMaterial({color:0xd6d0c4,roughness:.92});
  [[0,-13.25,50,15.5],[-3.9,13.25,44.2,15.5],[23.9,13.25,4.2,15.5],[20,6.8,3.6,2.6],[20,19.45,3.6,5.1],[-14.75,0,20.5,11],[14.75,0,20.5,11]].forEach(([x,z,w,d])=>{
   const deck=new THREE.Mesh(new THREE.BoxGeometry(w,.06,d),roofDeckMaterial);deck.position.set(x,roofY-.035,z);scene.add(deck);
  });
  atriumBalustrade(roofY-.28);
  // Railing kaca perimeter dan railing atrium menjadi pengaman rooftop terbuka.
  const railMat=new THREE.MeshStandardMaterial({color:0xb9dce5,transparent:true,opacity:.34,depthWrite:false,roughness:.18,metalness:.12});
  [[0,-21,50,.08],[0,21,50,.08],[-25,0,.08,42],[25,0,.08,42]].forEach(([x,z,w,d])=>{const g=new THREE.Mesh(new THREE.BoxGeometry(w,1.15,d),railMat);g.position.set(x,roofY+.58,z);scene.add(g)});
  [[0,-21,50,.08],[0,21,50,.08],[-25,0,.08,42],[25,0,.08,42]].forEach(([x,z,w,d])=>box(w,.08,d,0x82969e,x,roofY+1.18,z));
  label("LANTAI 4 · ROOFTOP TERBUKA",null,0,roofY+3.2,-18,4.2);
  // Kolam renang dengan coping batu, air jernih dan tangga masuk.
  const poolX=-12,poolZ=-7;
  box(15.5,.42,9.5,0x8d9b9c,poolX,roofY+.12,poolZ);
  const poolWater=new THREE.Mesh(new THREE.BoxGeometry(14.6,.22,8.6),new THREE.MeshPhysicalMaterial({color:0x39bde0,transparent:true,opacity:.78,roughness:.12,metalness:.08,clearcoat:.8,clearcoatRoughness:.08}));poolWater.position.set(poolX,roofY+.38,poolZ);scene.add(poolWater);
  for(let n=0;n<4;n++)box(.75,.12,.32,0xe8ece8,poolX-5.6+n*.78,roofY+.15,poolZ+5.0);
  label("Kolam Renang Rooftop",null,poolX,roofY+2.8,poolZ-5.4,3.1);
  // Deck kayu, sun loungers, payung dan shower outdoor.
  box(9,.12,5.2,0x987653,7,roofY+.08,-8.2);
  for(let i=0;i<3;i++){const x=4.2+i*2.6;box(1.8,.18,.78,0xe8e1d3,x,roofY+.28,-8.6);box(1.8,.12,.16,0xc8bba7,x,roofY+.56,-8.9)}
  const umbrella=new THREE.Mesh(new THREE.ConeGeometry(1.7,.55,12),new THREE.MeshStandardMaterial({color:0xf1e5cf,roughness:.82}));umbrella.position.set(7,roofY+2.35,-5.7);scene.add(umbrella);
  box(.16,2.1,.16,0x765038,7,roofY+1.1,-5.7);
  // Taman hijau berlapis dengan bed tanaman dan bunga beragam warna.
  const beds=[[-17,8,10,6],[-4,13,11,5],[12,11,10,6],[19,-2,5,11],[-19,-17,8,3]];
  beds.forEach(([x,z,w,d])=>{box(w,.34,d,0x6f8b5e,x,roofY+.18,z);box(w-.25,.08,d-.25,0x405f3d,x,roofY+.39,z)});
  const flowerColors=[0xe76f8a,0xf4c95d,0xb58bd4,0xfff2e0,0xe76f51,0x7ac7a2,0xf08ab2];
  // Instanced flower geometry keeps the rooftop lush while reducing hundreds
  // of individual draw calls to a small, fixed set of batches.
  const flowerPositions=flowerColors.map(()=>[]);
  const stemPositions=[],centerPositions=[],leafPositions=[];
  let flowerIndex=0;
  beds.forEach(([x,z,w,d])=>{
   for(let i=0;i<22;i++){
    const fx=x-w*.42+(i%6)*(w*.16),fz=z-d*.38+Math.floor(i/6)*(d*.23);
    const colorIndex=flowerIndex%flowerColors.length;
    flowerPositions[colorIndex].push([fx,fz]);
    stemPositions.push([fx,fz]);
    centerPositions.push([fx,fz]);
    if(flowerIndex%2===0)leafPositions.push([fx,fz]);
    flowerIndex++;
   }
  });
  const flowerDummy=new THREE.Object3D();
  function addInstances(geometry,material,positions,transform){
   if(!positions.length)return;
   const batch=new THREE.InstancedMesh(geometry,material,positions.length);
   positions.forEach((position,index)=>{
    const values=transform(position,index);
    flowerDummy.position.set(values.x,values.y,values.z);
    flowerDummy.rotation.set(values.rx||0,values.ry||0,values.rz||0);
    flowerDummy.scale.set(values.sx||1,values.sy||1,values.sz||1);
    flowerDummy.updateMatrix();batch.setMatrixAt(index,flowerDummy.matrix);
   });
   batch.instanceMatrix.needsUpdate=true;batch.castShadow=true;batch.receiveShadow=true;scene.add(batch);
  }
  const stemGeometry=new THREE.CylinderGeometry(.035,.05,.62,6);
  const stemMaterial=new THREE.MeshStandardMaterial({color:0x39734a,roughness:.9});
  addInstances(stemGeometry,stemMaterial,stemPositions,([x,z])=>({x,y:roofY+.78,z}));
  const centerGeometry=new THREE.SphereGeometry(.105,8,6);
  const centerMaterial=new THREE.MeshStandardMaterial({color:0xe8b84c,roughness:.7});
  addInstances(centerGeometry,centerMaterial,centerPositions,([x,z])=>({x,y:roofY+1.12,z}));
  const petalGeometry=new THREE.SphereGeometry(.16,8,6);
  flowerPositions.forEach((positions,colorIndex)=>{
   const petalMaterial=new THREE.MeshStandardMaterial({color:flowerColors[colorIndex],roughness:.82});
   const petalTransforms=[];
   positions.forEach(([x,z])=>{
    for(let k=0;k<5;k++){
     const a=k*Math.PI*2/5;
     petalTransforms.push({x:x+Math.cos(a)*.18,y:roofY+1.12,z:z+Math.sin(a)*.18,sy:.72});
    }
   });
   addInstances(petalGeometry,petalMaterial,petalTransforms,position=>position);
  });
  const leafGeometry=new THREE.SphereGeometry(.14,8,6);
  const leafMaterial=new THREE.MeshStandardMaterial({color:0x4f8a52,roughness:.9});
  addInstances(leafGeometry,leafMaterial,leafPositions,([x,z])=>({x:x+.16,y:roofY+.78,z,sx:1,sy:.35,sz:.5}));
  // Pohon peneduh dalam planter rendah, pergola kecil hanya sebagai aksen (bukan atap gedung).
  [[-21,5],[-1,17],[13,-16]].forEach(([x,z])=>{box(2.1,.5,2.1,0x92765b,x,roofY+.25,z);const trunk=new THREE.Mesh(new THREE.CylinderGeometry(.13,.2,2.3,8),new THREE.MeshStandardMaterial({color:0x765038}));trunk.position.set(x,roofY+1.55,z);scene.add(trunk);const crown=new THREE.Mesh(new THREE.SphereGeometry(1.25,12,10),new THREE.MeshStandardMaterial({color:0x4c8754,roughness:.95}));crown.position.set(x,roofY+3,z);crown.scale.set(1.1,1,.95);scene.add(crown)});
  // Area duduk santai dan jalur pedestrian sempit yang menghubungkan kolam dan taman.
  box(7,.12,1.5,0x8d6e63,7,roofY+.2,7);box(7,.08,1.6,0xd7ccc8,7,roofY+.3,7);
  for(let i=0;i<4;i++){box(.68,.12,.68,0x617b68,4.2+i*1.85,roofY+.28,5.7)}
  box(1.6,.1,8.5,0xc8bda9,0,roofY+.08,5.2);
  label("Taman Bunga & Lounge",null,10,roofY+3.2,14,3.2);
  // Cafe and pantry are built once in the ground-floor facility plan below.
     // REALISTIC OFFICE MASTER PLAN: public ground floor, operational floor and executive floor.
   const wallSolid=0xe8e5dc,wallPrivacy=0xd8d9d0,glassPartition=new THREE.MeshStandardMaterial({color:0xb8dce7,transparent:true,opacity:.32,depthWrite:false,roughness:.2,metalness:.08}),doorFrame=0x87999d,floorStone=0xd9d5ca,floorOak=0xb18c69;
   function roomShell({name,x,z,w,d,y=0,doorSide="south",doorOffset=0,doorWidth=1.8,privacy=false,wood=false}){
    box(w,.08,d,wood?floorOak:floorStone,x,y+.04,z);
    const h=2.85,t=.16,baseH=privacy?h:1.08,upperH=h-baseH,wallMat=privacy?wallPrivacy:wallSolid;
    const solid=(ww,hh,dd,xx,yy,zz)=>box(ww,hh,dd,wallMat,xx,yy,zz);
    const glazed=(ww,hh,dd,xx,yy,zz)=>{const p=new THREE.Mesh(new THREE.BoxGeometry(ww,hh,dd),glassPartition);p.position.set(xx,yy,zz);scene.add(p);};
    function horizontalWall(zw,hasDoor){
     const left=x-w/2,right=x+w/2,a=x+doorOffset-doorWidth/2,b=x+doorOffset+doorWidth/2;
     (hasDoor?[[left,a],[b,right]]:[[left,right]]).forEach(([lo,hi])=>{if(hi<=lo)return;const cx=(lo+hi)/2,len=hi-lo;solid(len,baseH,t,cx,y+baseH/2,zw);if(privacy)solid(len,upperH,t,cx,y+baseH+upperH/2,zw);else glazed(len,upperH,t,cx,y+baseH+upperH/2,zw);});
     if(hasDoor){const cx=x+doorOffset;solid(doorWidth-.08,.16,t,cx,y+h-.08,zw);[-1,1].forEach(s=>box(.09,h,.12,doorFrame,cx+s*doorWidth/2,y+h/2,zw));const leaf=new THREE.Mesh(new THREE.BoxGeometry(doorWidth-.16,2.22,.065),glassPartition);leaf.position.set(cx,y+1.11,zw+(doorSide==="south"?-.22:.22));leaf.rotation.y=doorSide==="south"?-.12:.12;scene.add(leaf);box(.035,.22,.06,doorFrame,cx+doorWidth*.34,y+1.08,zw+(doorSide==="south"?-.17:.17));}
    }
    function verticalWall(xw,hasDoor){
      if(!hasDoor){solid(t,baseH,d,xw,y+baseH/2,z);if(privacy)solid(t,upperH,d,xw,y+baseH+upperH/2,z);else glazed(t,upperH,d,xw,y+baseH+upperH/2,z);return;}
      const back=z-d/2,front=z+d/2,a=z+doorOffset-doorWidth/2,b=z+doorOffset+doorWidth/2;
      [[back,a],[b,front]].forEach(([lo,hi])=>{if(hi<=lo)return;const cz=(lo+hi)/2,len=hi-lo;solid(t,baseH,len,xw,y+baseH/2,cz);if(privacy)solid(t,upperH,len,xw,y+baseH+upperH/2,cz);else glazed(t,upperH,len,xw,y+baseH+upperH/2,cz);});
      const cz=z+doorOffset;solid(t,.16,doorWidth-.08,xw,y+h-.08,cz);[-1,1].forEach(side=>box(.12,h,.09,doorFrame,xw,y+h/2,cz+side*doorWidth/2));
      const leaf=new THREE.Mesh(new THREE.BoxGeometry(.065,2.22,doorWidth-.16),glassPartition);leaf.position.set(xw+(doorSide==="east"?-.22:.22),y+1.11,cz);leaf.rotation.y=doorSide==="east"?Math.PI/2:-Math.PI/2;scene.add(leaf);
      box(.06,.22,.035,doorFrame,xw+(doorSide==="east"?-.17:.17),y+1.08,cz+doorWidth*.34);
     }
    horizontalWall(z-d/2,doorSide==="north");horizontalWall(z+d/2,doorSide==="south");verticalWall(x-w/2,doorSide==="west");verticalWall(x+w/2,doorSide==="east");
    label(name,null,x,y+3.05,z-d/2+.55,2.5);
   }
   function addPlant(x,z,y=0,scale=1){
    const pot=new THREE.Mesh(new THREE.CylinderGeometry(.25*scale,.19*scale,.42*scale,18),new THREE.MeshStandardMaterial({color:0x9b7558,roughness:.82}));pot.position.set(x,y+.21*scale,z);scene.add(pot);
    const stem=new THREE.Mesh(new THREE.CylinderGeometry(.035*scale,.06*scale,.85*scale,8),new THREE.MeshStandardMaterial({color:0x6b7950,roughness:.94}));stem.position.set(x,y+.82*scale,z);scene.add(stem);
    const lm=new THREE.MeshStandardMaterial({color:0x5d815b,roughness:.94});for(let i=0;i<6;i++){const a=i*Math.PI/3,leaf=new THREE.Mesh(new THREE.SphereGeometry(.22*scale,10,8),lm);leaf.position.set(x+Math.cos(a)*.24*scale,y+1.12*scale+(i%2)*.12*scale,z+Math.sin(a)*.24*scale);leaf.scale.set(.55,1.55,.48);leaf.rotation.z=-Math.cos(a)*.5;leaf.rotation.x=Math.sin(a)*.35;scene.add(leaf);}
   }
   function addChair(x,z,y=0,rot=0,color=0x52645e){const g=new THREE.Group();g.position.set(x,y,z);g.rotation.y=rot;scene.add(g);box(.62,.13,.62,color,0,.43,0,g);box(.62,.62,.13,color,0,.79,-.24,g);box(.08,.4,.08,0x65777b,-.22,.2,-.2,g);box(.08,.4,.08,0x65777b,.22,.2,-.2,g);return g;}
   function addTable(x,z,w=2.4,d=1.1,y=0,color=0x8e6c4f){box(w,.12,d,color,x,y+.78,z);box(w-.08,.04,d-.08,0xd9cbb7,x,y+.86,z);[-w*.38,w*.38].forEach(dx=>[-d*.34,d*.34].forEach(dz=>box(.09,.76,.09,0x665b4d,x+dx,y+.38,z+dz)));}
   // FLOOR 1 — visitor entry and shared facilities.
   roomShell({name:"LOBI & RESEPSIONIS",x:0,z:15.7,w:16,d:7.8,doorSide:"south",doorWidth:2.2,wood:true});
   addTable(0,13.9,4.8,.95,0,0x785b45);box(4.5,.08,.78,0xe6dfd2,0,1.27,13.9);box(.38,.5,.04,0x24343a,0,1.58,13.43);label("PARENTING",null,0,2.15,13.3,1.35);
   [-4.8,4.8].forEach(x=>{addChair(x,17.15,0,x<0?-.12:.12,0x687d70);addChair(x+(x<0?1.25:-1.25),17.15,0,x<0?-.12:.12,0x687d70);});box(1.25,.38,.62,0x9b7c5c,0,17.2,0);addPlant(-6.6,13.2);addPlant(6.6,13.2);label("AREA TUNGGU TAMU",null,0,3,18.3,2.1);
   roomShell({name:"RUANG RAPAT UTAMA · 13 KURSI",x:13,z:3,w:16,d:10,doorSide:"south",doorWidth:2,wood:true});
   addTable(13,2.5,8.2,2.25);for(let i=0;i<6;i++){addChair(9.1+i*1.56,-.2);addChair(9.1+i*1.56,5.15,0,Math.PI);}addChair(13,1.05,0,Math.PI/2,0x49645b);box(6.4,2.35,.14,0x1a2930,13,2.05,-1.82);box(6.1,2.08,.025,0x527c86,13,2.05,-1.91);label("LAYAR PRESENTASI & VIDEO KONFERENSI",null,13,3.05,-2.5,2.1);
   roomShell({name:"KAFE & PANTRY KARYAWAN",x:-14,z:3,w:12,d:10,doorSide:"south",doorWidth:1.8,wood:true});
   box(5.5,1,.85,0x76553d,-14,.5,-.35);box(5.55,.1,.9,0xd8c9b5,-14,1.05,-.35);for(let i=0;i<4;i++)addChair(-16.1+i*1.4,1.1,0,Math.PI,0x687d70);addTable(-14,3.6,2.2,.95);addChair(-15.7,3.6,0,Math.PI);addChair(-12.3,3.6);addTable(-14,5.8,2.2,.95);addChair(-15.7,5.8,0,Math.PI);addChair(-12.3,5.8);label("AREA MAKAN & ISTIRAHAT",null,-14,3,7.2,2.1);
   roomShell({name:"MUSHOLLA",x:-15,z:-9,w:10.8,d:12,doorSide:"east",doorWidth:1.5,privacy:true});box(7,.12,.18,0xd9d3c6,-16,.08,-14.55);for(let row=0;row<2;row++)for(let col=0;col<5;col++)box(1.05,.035,.62,(row+col)%2?0xc9d7b8:0xe4d7b9,-18.5+col*1.25,.16,-11.5+row*1.65);box(.16,2.1,.12,0x8c765d,-16,1.2,-14.78);label("ARAH KIBLAT",null,-16,2.25,-14.4,1.2);
   roomShell({name:"AREA WUDHU",x:-7.3,z:-9,w:4.5,d:8,doorSide:"west",doorWidth:1.5,privacy:true});for(let i=0;i<3;i++){box(.72,.16,.55,0xc8d1cf,-8.55+i*1.25,-.02,-7.3);box(.62,.12,.42,0x9fc4c9,-8.55+i*1.25,.12,-7.3);}
   roomShell({name:"RUANG SERVER · AKSES TERBATAS",x:17,z:-8,w:8,d:8,doorSide:"south",doorWidth:1.4,privacy:true});for(let i=0;i<4;i++){box(.82,2.25,.95,0x34444e,13.8+i*2.05,1.16,-9.2);box(.7,.035,.035,0x59b6c8,13.8+i*2.05,1.6,-8.7);box(.7,.035,.035,0x59b6c8,13.8+i*2.05,1.35,-8.7);}box(1.1,1.7,.62,0xe5e8e4,20.2,.85,-5.4);label("PENDINGIN PRESISI",null,20.2,2.8,-5.4,1.3);
   roomShell({name:"TOILET & SANITASI · LANTAI 1",x:0,z:-17,w:8,d:5,doorSide:"south",doorWidth:1.5,privacy:true});for(let i=0;i<3;i++){box(1.1,1.85,.12,0xc4c9c5,-2.6+i*2.6,.93,-17.7);box(.7,.42,.72,0xf1f0e9,-2.6+i*2.6,.22,-16.2);}
   roomShell({name:"GUDANG & HOUSEKEEPING",x:8,z:-17,w:6,d:5,doorSide:"south",doorWidth:1.4,privacy:true});for(let i=0;i<3;i++)box(1.45,2.05,.42,0x8a765f,6.1+i*1.85,1.05,-17);
   box(5.2,.08,4.8,0xc8d2cf,20.2,.08,-17.2);label("LOBI LIFT",null,20.2,3.1,-17.2,1.8);box(5.2,.08,4.8,0xc8d2cf,20.2,.08,8.2);label("TANGGA UTAMA",null,20.2,3.1,8.2,1.8);
   const pathMat=0xc9c5ba;box(2.4,.025,41,pathMat,-22.4,.085,0);box(2.4,.025,41,pathMat,22.4,.085,0);box(46,.025,2.2,pathMat,0,.085,20.5);box(46,.025,2.2,pathMat,0,.085,-20.5);label("SIRKULASI UTAMA",null,0,2.9,8.9,2);label("LANTAI 1 · PUBLIK & FASILITAS BERSAMA",null,0,4.1,20.4,3.7);
   // FLOOR 2 — departemen disusun berdampingan pada dua sayap atrium.
   // Hub lama dihapus agar tidak memotong susunan suite atau menciptakan lorong lebar.
   roomShell({name:"TOILET & SANITASI · LANTAI 2",x:-14,z:15,w:8,d:5,y:6,doorSide:"south",doorWidth:1.5,privacy:true});for(let i=0;i<2;i++){box(1.1,1.85,.12,0xc4c9c5,-16.3+i*2.6,6.93,14.3);box(.7,.42,.72,0xf1f0e9,-16.3+i*2.6,6.22,15.8);}label("LANTAI 2 · OPERASIONAL",null,0,10.1,-22.2,3.5);
   // FLOOR 3 — executive suite, dedicated boardroom, guest lounge and secretariat.
   roomShell({name:"RUANG RAPAT DIREKSI · 10 KURSI",x:13,z:0,w:16,d:10,y:12,doorSide:"south",doorWidth:2,wood:true});addTable(13,0,7.2,2,12);for(let i=0;i<5;i++){addChair(10.3+i*1.35,-2,12,0);addChair(10.3+i*1.35,2,12,Math.PI);}box(5.5,2.15,.14,0x1a2930,13,14.1,-4.55);box(5.2,1.9,.025,0x527c86,13,14.1,-4.64);label("BOARDROOM & PRESENTASI",null,13,15.15,-4.8,2);
   roomShell({name:"LOUNGE EKSEKUTIF & TAMU",x:-14,z:0,w:12,d:9,y:12,doorSide:"south",doorWidth:1.8,wood:true});[-17,-14,-11].forEach(x=>{addChair(x,0,12,0,0x718276);addChair(x,2.1,12,Math.PI,0x718276);});box(2.2,.42,1,0x9b7c5c,-14,12.42,1.05);addPlant(-18.6,-2.8,12,.8);
   roomShell({name:"SEKRETARIAT DIREKSI",x:6,z:15,w:12,d:8,y:12,doorSide:"south",doorWidth:1.6,privacy:true});addTable(6,14.3,3.2,1.25,12);addChair(6,16.2,12,Math.PI);box(4.6,1.65,.5,0x8b765f,9.1,12.85,17.3);roomShell({name:"TOILET & SANITASI · LANTAI 3",x:-14,z:15,w:8,d:5,y:12,doorSide:"south",doorWidth:1.5,privacy:true});for(let i=0;i<2;i++){box(1.1,1.85,.12,0xc4c9c5,-16.3+i*2.6,12.93,14.3);box(.7,.42,.72,0xf1f0e9,-16.3+i*2.6,12.22,15.8);}label("LANTAI 3 · EKSEKUTIF",null,0,16.1,-22.2,3.5);
   roomShell({name:"RUANG KOORDINASI MANAJEMEN",x:-2.5,z:-14.5,w:8,d:8,y:12,doorSide:"south",doorWidth:1.5,privacy:true});addTable(-2.5,-14.5,2.4,1.1,12);addChair(-2.5,-12.4,12,Math.PI);label("AREA MANAJEMEN",null,-2.5,15.1,-17.4,1.8);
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
  function desk(x,z,rot,color,big=false,y=0){
   const group=new THREE.Group();group.position.set(x,y,z);group.rotation.y=rot;scene.add(group);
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
   // A small canvas-generated work interface makes every monitor visibly active without external assets.
   const display=document.createElement("canvas");display.width=512;display.height=320;
   const ctx=display.getContext("2d"),screenIndex=SC.length;
   const palettes=["#6f9d8a","#d29a62","#6b9bb2","#8e87ad","#c17d69"];
   const accent=palettes[screenIndex%palettes.length];
   ctx.fillStyle="#101d29";ctx.fillRect(0,0,512,320);
   ctx.fillStyle="#1d3040";ctx.fillRect(0,0,512,34);
   ctx.fillStyle="#dce8ec";ctx.font="bold 15px sans-serif";
   const screenTitles=["DASHBOARD DIREKSI","RISET & REFERENSI","EDITOR NASKAH","QUALITY CHECKLIST","STUDIO VISUAL","AUDIO WORKSTATION","LISENSI & ASET","TIMELINE EDITING","ARSIP KONTEN","EDITORIAL REVIEW","PUBLISHER YOUTUBE","ANALITIK KONTEN"];
   ctx.fillText(screenTitles[screenIndex]||"WORKSPACE",16,22);
   ctx.fillStyle="#263b4b";ctx.fillRect(12,48,90,260);
   for(let n=0;n<7;n++){ctx.fillStyle=n===screenIndex%7?accent:"#476070";ctx.fillRect(22,64+n*31,68,7);}
   ctx.fillStyle="#e4edf0";ctx.font="bold 12px sans-serif";ctx.fillText(screenIndex%3===0?"Ringkasan pekerjaan":"Dokumen aktif",120,67);
   ctx.fillStyle="#294455";ctx.fillRect(116,82,378,210);
   if(screenIndex%4===0){
    for(let n=0;n<4;n++){ctx.fillStyle="#3c5869";ctx.fillRect(130+n*88,100,76,54);ctx.fillStyle=accent;ctx.fillRect(130+n*88,100,76,5);}
    ctx.strokeStyle=accent;ctx.lineWidth=4;ctx.beginPath();for(let n=0;n<7;n++){const x=140+n*52,y=245-Math.sin(n*.9+screenIndex)*54-n*3;n?ctx.lineTo(x,y):ctx.moveTo(x,y);}ctx.stroke();
   }else if(screenIndex%4===1){
    for(let n=0;n<8;n++){ctx.fillStyle=n%3===0?accent:"#6b8795";ctx.fillRect(132,101+n*22,120+(n%4)*53,6);}
    ctx.fillStyle="#a9c5ce";ctx.fillRect(390,100,82,130);
   }else if(screenIndex%4===2){
    for(let n=0;n<5;n++){ctx.fillStyle="#415e70";ctx.fillRect(130,102+n*34,330,22);ctx.fillStyle=palettes[n%palettes.length];ctx.fillRect(130,102+n*34,58+(n*37)%200,22);}
   }else{
    for(let n=0;n<5;n++){ctx.fillStyle="#486476";ctx.fillRect(130,101+n*34,340,22);ctx.fillStyle=accent;ctx.fillRect(140,108+n*34,12,9);ctx.fillStyle="#c6d5dc";ctx.fillRect(164,108+n*34,110+(n%3)*45,7);}
   }
   const texture=new THREE.CanvasTexture(display);texture.encoding=THREE.sRGBEncoding;
   const screenMaterial=new THREE.MeshStandardMaterial({color:0xffffff,map:texture,emissive:0xffffff,emissiveMap:texture,emissiveIntensity:.72,roughness:.42,metalness:.02});
   const screen=new THREE.Mesh(new THREE.PlaneGeometry(.9,.55),screenMaterial);
   screen.position.set(0,1.45,1.469);screen.rotation.y=Math.PI;group.add(screen);SC.push(screen);
   POS.push(new THREE.Vector3(x+Math.sin(rot)*1.5,1.6,z+Math.cos(rot)*1.5));
  }
  // Workstation CEO terpisah; karyawan lain ditempatkan pada suite operasional/koordinasi masing-masing.
  // quality/lisensi, editing/arsip, serta publikasi/analitik.
  // Urutan ini dipasangkan dengan seat[] pada halaman agar avatar duduk tepat di kursinya.
  const roomSeatPositions=[[-17.3,-15.4,0,12],[-17.3,-6.4,0,6],[-13.7,-6.4,0,6],[13.7,-15.4,0,6],[-17.3,2.6,0,6],[17.3,-15.4,0,6],[-13.7,2.6,0,6],[13.7,-6.4,0,6],[17.3,-6.4,0,6],[-4.2,-14.5,0,12],[8.7,2.6,0,6],[12.3,2.6,0,6]];
  roomSeatPositions.forEach(([x,z,rot,y])=>WK.push([x,z,rot,y]));
  // Hanya satu workstation eksekutif berada di ruang CEO; manajer dipindahkan ke ruang koordinasi terpisah.
  // Meja Publikasi & Analitik tetap berukuran standar seperti workstation operasional lainnya.
  for(let i=0;i<12;i++)desk(WK[i][0],WK[i][1],WK[i][2],colors[i]??0x37474f,i===0,WK[i][3]);
  return {WK,POS,SC};
 }

 function createAvatar({bodyColor,skinColor=0xe0ac7b,hairColor=0x1b1b1b,scale=1,seated=false}={}){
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
  // Seated legs remain static; walking legs use independent hip and knee pivots.
  const legPivots=[],kneePivots=[];
  [-.175,.175].forEach(x=>{
   if(seated){
    const thigh=cylinder(group,trouser,.125,.14,.58,x,.43,.27,20);thigh.rotation.x=Math.PI/2;
    sphere(group,trouser,x,.43,.56,.13,.13,.13,20);
    cylinder(group,trouser,.105,.12,.43,x,.22,.57,20);
    sphere(group,shoe,x,.075,.76,.145,.085,.24);
    sphere(group,sole,x,.035,.77,.145,.035,.235);
   }else{
    const upper=new THREE.Group();upper.position.set(x,.51,0);group.add(upper);
    cylinder(upper,trouser,.115,.13,.46,0,-.22,0,20);
    sphere(upper,trouser,0,-.46,0,.12,.14,.13,20);
    const lower=new THREE.Group();lower.position.set(0,-.46,0);upper.add(lower);
    cylinder(lower,trouser,.105,.12,.39,0,-.19,0,20);
    sphere(lower,shoe,0,-.405,.105,.145,.085,.25);
    sphere(lower,sole,0,-.445,.11,.145,.035,.245);
    legPivots.push(upper);kneePivots.push(lower);
   }
  });
  // Tailored torso with shoulder volume, collar, placket and pocket stitching.
  sphere(hip,fabric,0,.63,0,.365,.49,.235,32);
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
  sphere(hip,skin,0,1.43,0,.295,.365,.275,40);
  sphere(hip,skinShade,0,1.205,.075,.19,.115,.19,24);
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
   sphere(hip,skinShade,x,1.475,.224,.074,.061,.032,18);
   sphere(hip,eyeWhite,x,1.475,.245,.056,.041,.026,20);
   sphere(hip,iris,x,1.475,.268,.028,.032,.014,16);
   sphere(hip,eyeDark,x,1.475,.28,.014,.024,.008,14);
   sphere(hip,material(0xffffff,{roughness:.24}),x-.008,1.49,.287,.008,.01,.005,10);
   sphere(hip,eyelid,x,1.515,.242,.061,.012,.019,14);
   sphere(hip,eyelid,x,1.434,.247,.055,.009,.014,14);
   const brow=cylinder(hip,hairMat,.018,.018,.105,x,1.555,.235,8);brow.rotation.z=Math.PI/2;
  });
  // Upper/lower lip, subtle smile line and dimples.
  sphere(hip,material(0x965e58,{roughness:.86}),0,1.285,.267,.066,.014,.019,18);
  sphere(hip,material(0xb87570,{roughness:.88}),0,1.27,.266,.058,.012,.016,18);
  [-.072,.072].forEach(x=>sphere(hip,skinShade,x,1.292,.25,.012,.009,.008,10));
  // Layered scalp, side locks and curved strand highlights instead of a single helmet-like cap.
  const cap=new THREE.Mesh(new THREE.SphereGeometry(.315,36,28,0,Math.PI*2,0,Math.PI*.53),hairMat);cap.position.set(0,1.52,-.012);cap.castShadow=true;hip.add(cap);
  sphere(hip,hairMat,-.275,1.42,-.015,.075,.19,.11,20);
  sphere(hip,hairMat,.275,1.42,-.015,.075,.19,.11,20);
  sphere(hip,hairMat,0,1.27,-.12,.22,.11,.16,20);
  [-.16,-.055,.055,.16].forEach((x,i)=>{const lock=sphere(hip,i%2?hairHighlight:hairMat,x,1.685-(i%2)*.025,.205,.075,.105,.105,18);lock.rotation.z=(i-1.5)*-.12});
  for(let i=0;i<5;i++){
   const x=-.19+i*.095;
   const curve=new THREE.CatmullRomCurve3([new THREE.Vector3(x,1.68,.12),new THREE.Vector3(x+.025,1.73,.16),new THREE.Vector3(x+.055,1.69,.22)]);
   const strand=new THREE.Mesh(new THREE.TubeGeometry(curve,7,.009,5,false),hairHighlight);
   strand.castShadow=true;hip.add(strand);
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
  return {group,hip,arms,forearms,legPivots,kneePivots,seated};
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
 return {renderer,scene,camera,createAvatar,buildOfficeEnvironment,buildWorkstations,loadAvatarModel};
}
