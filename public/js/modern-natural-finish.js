/**
 * Modern Natural visual finish for the public 3D office.
 * Additive scene details only: existing workstations, room coordinates,
 * activity API, camera controls and employee state logic remain untouched.
 */
export function applyModernNaturalFinish({THREE,scene,renderer}={}){
 if(!THREE||!scene||!renderer)throw new TypeError("Three.js scene and renderer are required");
 const created=[];
 const add=(geometry,material,x,y,z,rx=0,ry=0,rz=0)=>{
  const mesh=new THREE.Mesh(geometry,material);
  mesh.position.set(x,y,z);mesh.rotation.set(rx,ry,rz);
  mesh.castShadow=true;mesh.receiveShadow=true;scene.add(mesh);created.push(mesh);return mesh;
 };
 const wood=new THREE.MeshStandardMaterial({color:0x987454,roughness:.82});
 const woodLight=new THREE.MeshStandardMaterial({color:0xb28c68,roughness:.78});
 const darkMetal=new THREE.MeshStandardMaterial({color:0x45544e,metalness:.48,roughness:.42});
 const ceramic=new THREE.MeshStandardMaterial({color:0xd8d1c2,roughness:.9});
 const leafMat=[
  new THREE.MeshStandardMaterial({color:0x567d5e,roughness:.94}),
  new THREE.MeshStandardMaterial({color:0x78966c,roughness:.92}),
  new THREE.MeshStandardMaterial({color:0x3f684d,roughness:.96})
 ];
 // Warm timber slat feature is aligned behind the cafe counter at its new location.
 for(let i=0;i<17;i++){
  const x=-16.35+i*.285;
  add(new THREE.BoxGeometry(.105,2.35,.12),i%3===0?woodLight:wood,x,1.25,-1.82);
 }
 add(new THREE.BoxGeometry(5.05,.12,.2),darkMetal,-14,.12,-1.82);
 add(new THREE.BoxGeometry(5.05,.12,.2),darkMetal,-14,2.42,-1.82);
 // Three restrained pendant fixtures are centered over the cafe seating.
 for(const x of [-16,-14,-12]){
  add(new THREE.CylinderGeometry(.012,.012,.52,8),darkMetal,x,2.95,3.1);
  add(new THREE.CylinderGeometry(.13,.24,.18,20),woodLight,x,2.62,3.1);
  const glow=new THREE.MeshStandardMaterial({color:0xffedc5,emissive:0xffd99a,emissiveIntensity:.72,roughness:.5});
  add(new THREE.SphereGeometry(.075,12,8),glow,x,2.5,3.1);
 }
 // Low ceramic planters and broad-leaf plants add a natural transition
 // between the main work area and the circulation space.
 const planter=(x,z,scale=1)=>{
  add(new THREE.CylinderGeometry(.27*scale,.21*scale,.42*scale,20),ceramic,x,.21*scale,z);
  add(new THREE.CylinderGeometry(.235*scale,.235*scale,.025*scale,18),
   new THREE.MeshStandardMaterial({color:0x44372b,roughness:1}),x,.425*scale,z);
  for(let i=0;i<7;i++){
   const a=i*Math.PI*2/7;
   const leaf=add(new THREE.SphereGeometry(1,14,10),leafMat[i%leafMat.length],
    x+Math.cos(a)*.22*scale,.9*scale+(i%3)*.12*scale,z+Math.sin(a)*.22*scale);
   leaf.scale.set(.12*scale,.38*scale,.085*scale);
   leaf.rotation.z=-Math.cos(a)*.48;leaf.rotation.x=Math.sin(a)*.4;
  }
  add(new THREE.SphereGeometry(.16*scale,14,10),leafMat[1],x,1.12*scale,z);
 };
 planter(-18.5,6.6,.9);
 planter(-9.5,6.6,.9);
 planter(-18.5,-.4,.82);
 // Department suites receive a consistent architectural lighting language.
 // Warm ceiling panels make each room readable without adding expensive point lights.
 const departments=[
  {x:-2.5,z:-14.5,floorY:12,accent:0x8eaa98},
  {x:-15.5,z:-5.5,floorY:6,accent:0xc29b70},
  {x:-15.5,z:3.5,floorY:6,accent:0x9b8db5},
  {x:12.5,z:-14.5,floorY:6,accent:0x7f9eae},
  {x:15.5,z:-5.5,floorY:6,accent:0xb28b72},
  {x:10.5,z:3.5,floorY:6,accent:0x8da58a}
 ];
 const warmGlow=new THREE.MeshStandardMaterial({color:0xfff1d6,emissive:0xffd99a,emissiveIntensity:.48,roughness:.42});
 departments.forEach((room,index)=>{
  // Slim suspended light panel above the workstation zone.
  const floorY=room.floorY,ceilingLightY=floorY+2.72;
  add(new THREE.BoxGeometry(1.7,.075,.48),darkMetal,room.x,ceilingLightY,room.z);
  add(new THREE.BoxGeometry(1.48,.025,.32),warmGlow,room.x,ceilingLightY-.055,room.z);
  // Threshold inlay sits on the actual floor level of this suite.
  const innerSide=room.x<0?1:-1;
  add(new THREE.BoxGeometry(.12,.035,1.9),new THREE.MeshStandardMaterial({color:room.accent,roughness:.82}),room.x+innerSide*5.1,floorY+.095,room.z);
  // Corner planting is raised to the correct storey and kept clear of the door.
  const px=room.x+(room.x<0?-3.7:3.7),pz=room.z+2.95;
  add(new THREE.CylinderGeometry(.2,.16,.32,16),ceramic,px,floorY+.16,pz);
  add(new THREE.CylinderGeometry(.17,.17,.02,16),new THREE.MeshStandardMaterial({color:0x44372b,roughness:1}),px,floorY+.33,pz);
  for(let leaf=0;leaf<5;leaf++){
   const a=leaf*Math.PI*2/5;
   const sprig=add(new THREE.SphereGeometry(1,12,9),leafMat[(index+leaf)%leafMat.length],
    px+Math.cos(a)*.13,floorY+.58+(leaf%2)*.08,pz+Math.sin(a)*.13);
   sprig.scale.set(.075,.24,.065);sprig.rotation.z=-Math.cos(a)*.4;
  }
 });
 // Executive lounge furniture is already placed by the floor-plan builder;
 // avoid a second legacy lounge set overlapping the main meeting room.
  // Fine linear coves and restrained metal reveals give each suite a finished architectural ceiling.
  // These are emissive surfaces rather than extra point lights, keeping the scene inexpensive.
  const coveGlow=new THREE.MeshStandardMaterial({color:0xfff3dc,emissive:0xffdba8,emissiveIntensity:.24,roughness:.72});
  const revealMetal=new THREE.MeshStandardMaterial({color:0x87958e,metalness:.42,roughness:.48});
  departments.forEach(room=>{
   const y=room.floorY+3.08;
   add(new THREE.BoxGeometry(4.65,.028,.045),coveGlow,room.x,y,room.z-4.18);
   add(new THREE.BoxGeometry(4.65,.028,.045),coveGlow,room.x,y,room.z+4.18);
   add(new THREE.BoxGeometry(.045,.028,7.95),revealMetal,room.x-5.18,y,room.z);
   add(new THREE.BoxGeometry(.045,.028,7.95),revealMetal,room.x+5.18,y,room.z);
  });
 // Studio Visual & Audio: compact production equipment placed inside its suite.
 // Geometry is intentionally lightweight and uses shared materials.
 const studioFloor=6,studioY=studioFloor;
 const studioBlack=new THREE.MeshStandardMaterial({color:0x26343a,metalness:.42,roughness:.48});
 const studioLens=new THREE.MeshStandardMaterial({color:0x172b35,metalness:.68,roughness:.22});
 const acoustic=new THREE.MeshStandardMaterial({color:0x536b65,roughness:.96});
 const softFabric=new THREE.MeshStandardMaterial({color:0xe6dfd1,emissive:0xffd9a0,emissiveIntensity:.42,roughness:.88});
 // Acoustic treatment: three slim vertical absorbers along the rear side.
 for(let i=0;i<3;i++){
  const px=-18.4+i*2.8;
  add(new THREE.BoxGeometry(1.35,1.75,.12),acoustic,px,studioY+1.18,7.58);
  for(let rib=0;rib<5;rib++){
   add(new THREE.BoxGeometry(.035,1.48,.035),darkMetal,px-.48+rib*.24,studioY+1.18,-12.83);
  }
 }
 // Camera tripod and camera body, angled toward the room's recording position.
 const tripodX=-18.7,tripodZ=3.7,tripodTop=studioY+1.45;
 add(new THREE.CylinderGeometry(.055,.07,.72,10),studioBlack,tripodX,studioY+.72,tripodZ);
 for(let leg=0;leg<3;leg++){
  const a=leg*Math.PI*2/3;
  const foot=add(new THREE.CylinderGeometry(.025,.04,.92,8),studioBlack,
   tripodX+Math.cos(a)*.29,studioY+.36,tripodZ+Math.sin(a)*.29);
  foot.rotation.z=Math.cos(a)*.52;foot.rotation.x=-Math.sin(a)*.52;
 }
 add(new THREE.BoxGeometry(.62,.38,.34),studioBlack,tripodX,tripodTop,tripodZ);
 add(new THREE.CylinderGeometry(.14,.14,.16,20),studioLens,tripodX,tripodTop,tripodZ+.23,Math.PI/2);
 add(new THREE.CylinderGeometry(.095,.095,.025,20),darkMetal,tripodX,tripodTop,tripodZ+.32,Math.PI/2);
 // Podcast microphone, boom arm and compact shock mount.
 const micX=-12.35,micZ=4.25;
 add(new THREE.CylinderGeometry(.035,.045,.9,10),studioBlack,micX,studioY+.48,micZ);
 add(new THREE.CylinderGeometry(.025,.025,.62,10),studioBlack,micX-.22,studioY+1.08,micZ);
 add(new THREE.SphereGeometry(.09,12,10),darkMetal,micX-.5,studioY+1.08,micZ);
 add(new THREE.CylinderGeometry(.09,.09,.32,16),studioBlack,micX-.5,studioY+1.27,micZ,Math.PI/2);
 add(new THREE.SphereGeometry(.105,12,10),softFabric,micX-.5,studioY+1.27,micZ);
 // Softbox on a narrow stand; the diffuser faces the recording position.
 const lightX=-12.05,lightZ=1.15;
 add(new THREE.CylinderGeometry(.035,.045,1.75,8),studioBlack,lightX,studioY+.88,lightZ);
 add(new THREE.BoxGeometry(.12,.12,.12),darkMetal,lightX,studioY+1.82,lightZ);
 add(new THREE.BoxGeometry(.82,.95,.12),softFabric,lightX,studioY+2.12,lightZ+.04);
 add(new THREE.BoxGeometry(.92,.045,.16),darkMetal,lightX,studioY+2.62,lightZ+.04);
 add(new THREE.BoxGeometry(.92,.045,.16),darkMetal,lightX,studioY+1.62,lightZ+.04);

 // Executive floor receives a quieter, more premium material palette without adding clutter.
 const executiveRug=new THREE.MeshStandardMaterial({color:0xc9c4b5,roughness:1});
 const rugBorder=new THREE.MeshStandardMaterial({color:0x9a866d,roughness:.92});
 const artCanvas=new THREE.MeshStandardMaterial({color:0xe5dfd1,roughness:.9});
 const brass=new THREE.MeshStandardMaterial({color:0x9b8057,metalness:.62,roughness:.38});
 // CEO private office: warm timber feature wall, restrained framed artwork and soft perimeter lighting.
 for(let i=0;i<13;i++){
  const x=-5.8+i*.27;
  add(new THREE.BoxGeometry(.075,2.18,.11),i%3===0?woodLight:wood,x,13.12,-18.58);
 }
 add(new THREE.BoxGeometry(3.55,.055,.12),brass,-4.2,12.08,-18.58);
 add(new THREE.BoxGeometry(3.55,.055,.12),brass,-4.2,14.16,-18.58);
 add(new THREE.BoxGeometry(2.2,.035,2.55),executiveRug,.45,12.105,-15.25);
 add(new THREE.BoxGeometry(2.08,.018,2.43),rugBorder,.45,12.13,-15.25);
 add(new THREE.BoxGeometry(1.18,.055,.075),brass,.45,13.58,-18.42);
 add(new THREE.BoxGeometry(1.02,.72,.045),artCanvas,.45,13.16,-18.42);
 add(new THREE.BoxGeometry(1.45,.08,.32),woodLight,.45,12.42,-12.2);
 // A slim indirect light line defines the CEO ceiling zone while preserving visual calm.
 add(new THREE.BoxGeometry(4.8,.025,.045),coveGlow,-4.2,15.02,-18.05);
 add(new THREE.BoxGeometry(4.8,.025,.045),coveGlow,-4.2,15.02,-10.95);
 // Management coordination room: its own identity, with a practical low storage wall and framed planning board.
 for(let i=0;i<9;i++){
  const x=-18.45+i*.31;
  add(new THREE.BoxGeometry(.085,1.95,.1),i%3===0?woodLight:wood,x,13.02,-18.42);
 }
 add(new THREE.BoxGeometry(2.65,.72,.48),wood,-14.65,12.38,-18.02);
 add(new THREE.BoxGeometry(2.48,.055,.42),woodLight,-14.65,12.77,-18.02);
 add(new THREE.BoxGeometry(1.75,.045,.06),brass,-14.65,14.18,-18.3);
 add(new THREE.BoxGeometry(1.58,.88,.045),artCanvas,-14.65,13.68,-18.3);
 add(new THREE.BoxGeometry(3.9,.025,.045),coveGlow,-15.5,15.02,-18.0);
 // Shared operational suites: matching desk-zone rugs soften the oak/stone transition.
 const suiteRug=new THREE.MeshStandardMaterial({color:0xd2cec3,roughness:1});
 departments.filter(room=>room.floorY===6).forEach(room=>{
  add(new THREE.BoxGeometry(3.6,.018,2.15),suiteRug,room.x,6.105,room.z+1.05);
  add(new THREE.BoxGeometry(3.42,.012,1.97),rugBorder,room.x,6.12,room.z+1.05);
 });
 // Small architectural accents make circulation feel intentional, not like leftover floor area.
 const wayfindingMat=new THREE.MeshStandardMaterial({color:0x64796c,roughness:.82});
 [-8.8,8.8].forEach(x=>{
  add(new THREE.BoxGeometry(.055,.035,5.4),brass,x,.12,0);
  add(new THREE.BoxGeometry(.11,.08,.11),wayfindingMat,x,.16,0);
 });
 // Keep the visual treatment warm and restrained on high-density mobile screens.
 renderer.toneMappingExposure=Math.min(renderer.toneMappingExposure||1.12,1.08);
 scene.background=new THREE.Color(0xe8e5d9);
 if(scene.fog)scene.fog.color.setHex(0xe8e5d9);
 return {createdObjects:created.length,dispose(){created.forEach(mesh=>{scene.remove(mesh);mesh.geometry?.dispose();if(Array.isArray(mesh.material))mesh.material.forEach(m=>m.dispose());else mesh.material?.dispose()})}};
}
