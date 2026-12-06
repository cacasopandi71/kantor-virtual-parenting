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
 // Keep the visual treatment warm and restrained on high-density mobile screens.
 renderer.toneMappingExposure=Math.min(renderer.toneMappingExposure||1.12,1.08);
 scene.background=new THREE.Color(0xe8e5d9);
 if(scene.fog)scene.fog.color.setHex(0xe8e5d9);
 return {createdObjects:created.length,dispose(){created.forEach(mesh=>{scene.remove(mesh);mesh.geometry?.dispose();if(Array.isArray(mesh.material))mesh.material.forEach(m=>m.dispose());else mesh.material?.dispose()})}};
}
