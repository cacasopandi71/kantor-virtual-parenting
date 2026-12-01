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
 return {renderer,scene,camera,createAvatar};
}
