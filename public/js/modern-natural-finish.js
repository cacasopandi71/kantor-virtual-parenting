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
 // Warm timber slat feature behind the existing cafe counter.
 for(let i=0;i<17;i++){
  const x=.72+i*.285;
  add(new THREE.BoxGeometry(.105,2.35,.12),i%3===0?woodLight:wood,x,1.25,9.48);
 }
 add(new THREE.BoxGeometry(5.05,.12,.2),darkMetal,3.0,.12,9.48);
 add(new THREE.BoxGeometry(5.05,.12,.2),darkMetal,3.0,2.42,9.48);
 // Three restrained pendant fixtures over the cafe zone.
 for(const x of [1.75,3.05,4.35]){
  add(new THREE.CylinderGeometry(.012,.012,.52,8),darkMetal,x,2.95,8.05);
  add(new THREE.CylinderGeometry(.13,.24,.18,20),woodLight,x,2.62,8.05);
  const glow=new THREE.MeshStandardMaterial({color:0xffedc5,emissive:0xffd99a,emissiveIntensity:.72,roughness:.5});
  add(new THREE.SphereGeometry(.075,12,8),glow,x,2.5,8.05);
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
 planter(1.05,7.55,.9);
 planter(5.35,7.55,.9);
 planter(-1.15,4.7,.82);
 // Department suites receive a consistent architectural lighting language.
 // Warm ceiling panels make each room readable without adding expensive point lights.
 const departments=[
  {x:-14,z:-17,floorY:12,accent:0x8eaa98},
  {x:0,z:-17,floorY:6,accent:0xc29b70},
  {x:14,z:-17,floorY:6,accent:0x9b8db5},
  {x:-14,z:17,floorY:6,accent:0x7f9eae},
  {x:0,z:17,floorY:6,accent:0xb28b72},
  {x:14,z:17,floorY:6,accent:0x8da58a}
 ];
 const warmGlow=new THREE.MeshStandardMaterial({color:0xfff1d6,emissive:0xffd99a,emissiveIntensity:.48,roughness:.42});
 departments.forEach((room,index)=>{
  // Slim suspended light panel above the workstation zone.
  const floorY=room.floorY,ceilingLightY=floorY+2.72;
  add(new THREE.BoxGeometry(1.7,.075,.48),darkMetal,room.x,ceilingLightY,room.z);
  add(new THREE.BoxGeometry(1.48,.025,.32),warmGlow,room.x,ceilingLightY-.055,room.z);
  // Threshold inlay sits on the actual floor level of this suite.
  add(new THREE.BoxGeometry(1.9,.035,.12),new THREE.MeshStandardMaterial({color:room.accent,roughness:.82}),room.x,floorY+.095,room.z-4.0);
  // Corner planting is raised to the correct storey and kept clear of desk footprints.
  const px=room.x+(index%2===0?3.55:-3.55),pz=room.z+2.95;
  add(new THREE.CylinderGeometry(.2,.16,.32,16),ceramic,px,floorY+.16,pz);
  add(new THREE.CylinderGeometry(.17,.17,.02,16),new THREE.MeshStandardMaterial({color:0x44372b,roughness:1}),px,floorY+.33,pz);
  for(let leaf=0;leaf<5;leaf++){
   const a=leaf*Math.PI*2/5;
   const sprig=add(new THREE.SphereGeometry(1,12,9),leafMat[(index+leaf)%leafMat.length],
    px+Math.cos(a)*.13,floorY+.58+(leaf%2)*.08,pz+Math.sin(a)*.13);
   sprig.scale.set(.075,.24,.065);sprig.rotation.z=-Math.cos(a)*.4;
  }
 });
 // Low lounge table and paired soft seats complete the existing garden-side break area.
 const loungeWood=new THREE.MeshStandardMaterial({color:0xa98260,roughness:.76});
 add(new THREE.CylinderGeometry(.48,.48,.09,24),loungeWood,14.5,.48,4.7);
 add(new THREE.CylinderGeometry(.07,.07,.42,16),darkMetal,14.5,.24,4.7);
 for(const x of [12.6,16.4]){
  add(new THREE.BoxGeometry(1.25,.42,.72),woodLight,x,.34,4.7);
  add(new THREE.BoxGeometry(1.25,.5,.14),woodLight,x,.72,4.42);
 }
 // Keep the visual treatment warm and restrained on high-density mobile screens.
 renderer.toneMappingExposure=Math.min(renderer.toneMappingExposure||1.12,1.08);
 scene.background=new THREE.Color(0xe8e5d9);
 if(scene.fog)scene.fog.color.setHex(0xe8e5d9);
 return {createdObjects:created.length,dispose(){created.forEach(mesh=>{scene.remove(mesh);mesh.geometry?.dispose();if(Array.isArray(mesh.material))mesh.material.forEach(m=>m.dispose());else mesh.material?.dispose()})}};
}
