/** Shared 3D renderer, camera, lighting and avatar primitives. No private dashboard data. */
export function createVirtualOfficeEngine({THREE,canvas,alpha=false,background=0xdcebf0,fog=true,shadows=false}={}){
 if(!THREE||!canvas)throw new TypeError("Three.js and a canvas are required");
 const renderer=new THREE.WebGLRenderer({canvas,antialias:true,alpha});
 renderer.setPixelRatio(Math.min(globalThis.devicePixelRatio||1,2));
 renderer.shadowMap.enabled=Boolean(shadows);if(shadows)renderer.shadowMap.type=THREE.PCFSoftShadowMap;
 const scene=new THREE.Scene();if(background!==null)scene.background=new THREE.Color(background);
 if(fog&&background!==null)scene.fog=new THREE.Fog(background,38,78);
 const camera=new THREE.PerspectiveCamera(45,1,.1,150);
 scene.add(new THREE.HemisphereLight(0xffffff,0x6b8a96,alpha ? 0.95 : 1));
 const sun=new THREE.DirectionalLight(0xffffff,alpha ? 0.7 : 0.85);sun.position.set(8,alpha?14:18,10);sun.castShadow=Boolean(shadows);scene.add(sun);
 const material=(color,options={})=>new THREE.MeshStandardMaterial({color,roughness:.75,...options});
 function buildOfficeEnvironment({THREE,scene,box,label,avatarCount=12}={}){
  if(!THREE||!scene||!box||!label)throw new TypeError("Scene, geometry and label adapters are required");
  const MX=-14;
  box(40,.3,24,0xa9cdd3,0,-.15,0);
  function tree(x,z){box(.3,1.2,.3,0x7a5230,x,.6,z);const crown=new THREE.Mesh(new THREE.SphereGeometry(1,14,10),new THREE.MeshStandardMaterial({color:0x4f9d69,roughness:.78}));crown.position.set(x,1.9,z);scene.add(crown)}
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
    const glass=new THREE.Mesh(new THREE.BoxGeometry(W,2.2,D),new THREE.MeshStandardMaterial({color:0x9fd4e4,transparent:true,opacity:.2,depthWrite:false,roughness:.2}));glass.position.set(X,2.1,Z);scene.add(glass);
    box(W,.15,D,0xf4f7f8,X,3.27,Z);
   });
  }
  glassWall(-10,-6.2,10.2,-6.2);glassWall(-10,6.2,10.2,6.2,[[12.5,14.5]]);
  glassWall(-10,-6.2,-10,6.2,[[5.3,7.1]]);glassWall(10.2,-6.2,10.2,6.2,[[5.3,7.1]]);
  glassWall(5.6,-6.2,5.6,-2.2);glassWall(5.6,-2.2,10.2,-2.2,[[1.6,3.2]]);
  label("Ruang CEO",null,8,3.6,-4.2,2.2);
  label("Ruang Kerja",null,-2,4,-6.2,2.4);
  box(5,1.6,.08,0xffffff,-3,2.2,-6.05);label("Papan Alur Kerja","Tren, Skrip, Cek, Video, Tayang",-3,2.2,-5.9,3.8);
  const clock=new THREE.Mesh(new THREE.CylinderGeometry(.35,.35,.06,24),new THREE.MeshStandardMaterial({color:0xffffff}));clock.rotation.x=Math.PI/2;clock.position.set(3.2,2.5,-6.05);scene.add(clock);
  box(.04,.28,.03,0x222222,3.2,2.56,-6);box(.2,.04,.03,0x222222,3.28,2.5,-6);
  box(2.4,2.2,.5,0x8d6e63,-8.6,1.1,-5.8);[0xe76f51,0x2a9d8f,0xe9c46a,0x3d5a80,0xb5838d,0x588157].forEach((c,i)=>box(.3,.5,.3,c,-9.5+i*.35,1.55,-5.5));
  function plant(x,z){const pot=new THREE.Mesh(new THREE.CylinderGeometry(.3,.22,.5,12),new THREE.MeshStandardMaterial({color:0xb5651d,roughness:.8}));pot.position.set(x,.25,z);scene.add(pot);const leaves=new THREE.Mesh(new THREE.SphereGeometry(.55,12,10),new THREE.MeshStandardMaterial({color:0x3f9a5a}));leaves.position.set(x,.95,z);scene.add(leaves)}
  plant(-9.3,1.8);plant(9.7,2.8);plant(-6.2,-5.5);plant(-9.3,-3.5);
  box(.55,1.1,.55,0xffffff,-.4,.55,-5.8);const cooler=new THREE.Mesh(new THREE.CylinderGeometry(.18,.18,.4,12),new THREE.MeshStandardMaterial({color:0x4cc9f0,transparent:true,opacity:.8}));cooler.position.set(-.4,1.3,-5.8);scene.add(cooler);
  box(4.4,1,.7,0x8d6e63,2.7,.5,-5.8);box(4.6,.06,.8,0xf2efe6,2.7,1.03,-5.8);box(.5,.6,.4,0x222b30,1.5,1.36,-5.8);box(.7,.05,.45,0x90a4ae,3.4,1.07,-5.8);box(.8,1.8,.7,0xdfe6e9,5,.9,-5.7);label("Pantry",null,2.7,2.7,-5.8,1.6);
  box(.8,1.05,3,0xe9e2d0,-9.1,.52,4.2);box(1,.08,3.2,0x37474f,-9.1,1.07,4.2);box(.08,.5,.7,0x1c2b33,-9.2,1.4,4.2);label("Resepsionis",null,-8.8,2.6,4.2,2.2);
  box(3,.03,2.6,0xb5838d,-7,.05,4.7);box(2.2,.45,.9,0xe07a5f,-7,.25,5.5);box(2.2,.6,.25,0xc8553d,-7,.65,5.95);box(1,.3,.7,0xf2efe6,-7,.15,4.4);
  glassWall(5.8,2.2,5.8,6.2);glassWall(5.8,2.2,10.2,2.2,[[.2,1.2]]);label("Ruang Rapat",null,8,3.7,4.2,2.2);
  box(2.8,.1,1.2,0x8d6e63,8,.85,4.2);box(.15,.8,.9,0x6d4c41,6.9,.4,4.2);box(.15,.8,.9,0x6d4c41,9.1,.4,4.2);
  box(2.2,1.1,.06,0x111c24,8,2,6.1);box(2,.9,.02,0x4cc9f0,8,2,6.06);
  const RS={0:[9.7,4.2,-Math.PI/2],11:[6.3,4.2,Math.PI/2],1:[7,3.05,0],2:[8,3.05,0],3:[9,3.05,0],4:[7,5.35,Math.PI],10:[8,5.35,Math.PI],7:[9,5.35,Math.PI]};
  Object.values(RS).forEach(p=>box(.6,.08,.6,0x37474f,p[0],.36,p[1]));
  // Shared server room shell. Private CEO-only rack screens are added by the CEO page.
  box(8.5,.04,5.5,0x3a4750,-4.75,.02,9.05);box(.9,2,1,0x5c6bc0,-8.3,1,10.9);
  glassWall(-9,11.8,-.5,11.8,[[3.5,4.7]]);glassWall(-9,6.3,-9,11.8);glassWall(-.5,6.3,-.5,11.8);
  label("Ruang Server",null,-4.75,4,9.05,2.6);
  return {MX,PR,IMAM,RS};
 }
 function buildWorkstations({THREE,scene,box,colors}={}){
  if(!THREE||!scene||!box||!Array.isArray(colors))throw new TypeError("Workstation scene and colors are required");
  const SC=[],POS=[],WK=[];
  function desk(x,z,rot,color,big=false){
   const group=new THREE.Group();group.position.set(x,0,z);group.rotation.y=rot;scene.add(group);
   box(big?2.6:2,.12,1.1,big?0x8d6e63:0xf3ead9,0,.85,1.2,group);
   [[-.9,.75],[.9,.75],[-.9,1.65],[.9,1.65]].forEach(p=>box(.1,.85,.1,0x7a8c93,p[0],.42,p[1],group));
   box(1,.65,.06,0x1c2b33,0,1.45,1.5,group);box(.8,.1,.7,0x37474f,0,.38,0,group);box(.8,.75,.1,0x37474f,0,.85,-.4,group);box(.12,.35,.12,0x90a4ae,0,.17,0,group);box(.5,.03,.25,0x222b30,0,.92,1,group);
   const screen=new THREE.Mesh(new THREE.PlaneGeometry(.9,.55),new THREE.MeshBasicMaterial({color}));screen.position.set(0,1.45,1.469);screen.rotation.y=Math.PI;group.add(screen);SC.push(screen);
   POS.push(new THREE.Vector3(x+Math.sin(rot)*1.5,1.6,z+Math.cos(rot)*1.5));
  }
  for(let i=0;i<11;i++){const row=i<6?0:1,col=row?11-i:i,x=-2+(col-2.5)*2.4,z=row?3.2:-3.2;WK.push([x,z,row?Math.PI:0]);}
  WK.push([7.8,-3.8,-Math.PI/2]);
  for(let i=0;i<11;i++)desk(WK[i][0],WK[i][1],WK[i][2],colors[i]??0x37474f,false);
  desk(WK[11][0],WK[11][1],WK[11][2],colors[11]??0x1d3557,true);
  return {WK,POS,SC};
 }

 function createAvatar({bodyColor,skinColor=0xe0ac7b,hairColor=0x1b1b1b,scale=1}={}){
  const group=new THREE.Group();group.scale.setScalar(scale);const dark=material(0x2b3a42);
  [-.18,.18].forEach(x=>{const leg=new THREE.Mesh(new THREE.CylinderGeometry(.12,.12,.5,10),dark);leg.position.set(x,.25,0);group.add(leg)});
  const hip=new THREE.Group();hip.position.y=.5;group.add(hip);
  const body=material(bodyColor),skin=material(skinColor),hairMat=material(hairColor);
  const torso=new THREE.Mesh(new THREE.CylinderGeometry(.42,.5,1.1,20),body);torso.position.y=.55;hip.add(torso);
  const head=new THREE.Mesh(new THREE.SphereGeometry(.36,24,20),skin);head.position.y=1.4;hip.add(head);
  const hair=new THREE.Mesh(new THREE.SphereGeometry(.385,24,16,0,Math.PI*2,0,Math.PI*.52),hairMat);hair.position.y=1.43;hair.rotation.x=-.25;hip.add(hair);
  [-.13,.13].forEach(x=>{const eye=new THREE.Mesh(new THREE.SphereGeometry(.045,10,8),material(0x111111));eye.position.set(x,1.43,.33);hip.add(eye)});
  const arms=[-.5,.5].map(x=>{const arm=new THREE.Group();arm.position.set(x,1,0);const limb=new THREE.Mesh(new THREE.CylinderGeometry(.09,.09,.75,10),body);limb.position.y=-.35;arm.add(limb);hip.add(arm);return arm});
  return {group,hip,arms};
 }
 return {renderer,scene,camera,createAvatar,buildOfficeEnvironment,buildWorkstations};
}
