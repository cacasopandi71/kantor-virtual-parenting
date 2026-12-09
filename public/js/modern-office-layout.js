/**
 * Multi-level animated-film-inspired office set.
 * Shared by the public office and authenticated CEO dashboard.
 * Coordinates are world-space; each workstation tuple is [x, z, rotationY, floorY].
 */
export function buildModernOffice({ THREE, scene, box, label, avatarCount = 12 } = {}) {
  if (!THREE || !scene || !box || !label) throw new TypeError("Three.js scene adapters are required");
  const floorY = [0, 4.25, 8.5], MX = -13;
  const mat = (color, options = {}) => new THREE.MeshStandardMaterial({ color, roughness: .78, ...options });
  const rounded = (w,h,d,color,x,y,z,parent=scene,options={}) => {
    const mesh = new THREE.Mesh(new THREE.BoxGeometry(w,h,d), mat(color,options));
    mesh.position.set(x,y,z); mesh.castShadow = true; mesh.receiveShadow = true; parent.add(mesh); return mesh;
  };
  const sphere = (r,color,x,y,z,parent=scene,scale=[1,1,1]) => {
    const m = new THREE.Mesh(new THREE.SphereGeometry(r,20,16),mat(color));
    m.position.set(x,y,z); m.scale.set(...scale); m.castShadow=true; m.receiveShadow=true; parent.add(m); return m;
  };
  const cyl = (rt,rb,h,color,x,y,z,parent=scene) => {
    const m=new THREE.Mesh(new THREE.CylinderGeometry(rt,rb,h,20),mat(color));
    m.position.set(x,y,z);m.castShadow=true;m.receiveShadow=true;parent.add(m);return m;
  };
  const tag=(name,x,y,z,w=2.8)=>label(name,null,x,y,z,w);
  const glass=(x,y,z,w,h,d)=>rounded(w,h,d,0xb9dce7,x,y,z,scene,{transparent:true,opacity:.28,depthWrite:false,roughness:.18,metalness:.08});
  const partition=(x1,z1,x2,z2,y,height=2.75,doorAt=null)=>{
    const horizontal=Math.abs(z2-z1)<.001, len=horizontal?Math.abs(x2-x1):Math.abs(z2-z1);
    const cx=(x1+x2)/2,cz=(z1+z2)/2,door=doorAt??0;
    const segments=door>0?[[0,(len-door)/2],[(len+door)/2,len]]:[[0,len]];
    for(const [a,b] of segments){if(b-a<.08)continue;const mx=horizontal?Math.min(x1,x2)+a+(b-a)/2:cx,mz=horizontal?cz:Math.min(z1,z2)+a+(b-a)/2;
      rounded(horizontal?b-a:.16,.32,horizontal?.16:b-a,0xe7edf0,mx,y+.16,mz);
      glass(mx,y+.32+(height-.44)/2,mz,horizontal?b-a:.1,height-.44,horizontal?.1:b-a);
      rounded(horizontal?b-a:.18,.12,horizontal?.18:b-a,0xf4f5f1,mx,y+height,mz);
    }
    if(door>0){const dx=horizontal?cx:cx,dz=horizontal?cz:cz;
      rounded(horizontal?door:.09,.08,horizontal?.09:door,0x9eafb5,dx,y+height*.95,dz);
      const leaf=rounded(horizontal?door*.88:.045,height*.84,horizontal?.045:door*.88,0x9fc7d1,dx,y+height*.48,dz,scene,{transparent:true,opacity:.24,roughness:.2});
      leaf.rotation.y=horizontal?0:0;
    }
  };
  const floor=(y,color=0xe9e5dc)=>rounded(34,.22,24,color,0,y-.11,0,scene,y>0?{transparent:true,opacity:.22,depthWrite:false,roughness:.72}:{});
  // Clean, open-front architectural cutaway: three furnished floors and an open rooftop.
  floor(floorY[0],0xd9e1dc); floor(floorY[1],0xe8e3d9); floor(floorY[2],0xe5e8e2);
  // The roof is a translucent architectural cutaway so the upper floor and the full interior remain visible.
  const roofDeck=new THREE.Mesh(new THREE.BoxGeometry(34,.22,24),mat(0xc8d8c8,{transparent:true,opacity:.18,depthWrite:false,roughness:.88}));
  roofDeck.position.set(0,floorY[2]+4.14,0);roofDeck.receiveShadow=false;scene.add(roofDeck);
  // Rear and side façade sections, intentionally open on the camera-facing side.
  for(const y of floorY){
    rounded(34,.22,.28,0xeff3f0,0,y+2.7,-12);
    rounded(.24,3.0,24,0xe9efed,-17,y+1.5,0);
    rounded(.24,3.0,24,0xe9efed,17,y+1.5,0);
    // Large glazed rear windows with warm mullions.
    for(let x=-14;x<=14;x+=4){glass(x,y+1.8,-11.78,3.5,1.75,.08);rounded(.055,1.9,.08,0x9aaeb5,x-1.75,y+1.8,-11.72);rounded(.055,1.9,.08,0x9aaeb5,x+1.75,y+1.8,-11.72);}
  }
  // Core: open stairwell void and elevator shaft stay aligned on all levels.
  rounded(5.2,.16,5.2,0x9ba9aa,0,floorY[0]+.02,0);
  for(const y of floorY){rounded(2.5,3.35,.16,0x536975,3.2,y+1.68,-1.2);glass(3.2,y+1.72,-1.1,1.5,2.65,.07);rounded(.08,2.5,.12,0xd6e3e4,2.48,y+1.45,-1.1);tag("LIFT",3.2,y+3.25,-1.1,1.1);}
  for(let level=0;level<3;level++){
    const y=floorY[level];
    for(let step=0;step<16;step++){
      const z=-2.4+step*.32;
      rounded(2.5,.16,.38,0xb8c2c0,-.25,y+.12+step*.22,z);
    }
    rounded(2.8,.16,.18,0x536975,-.25,y+1.45,2.2);
    tag("TANGGA TERBUKA",-.25,y+3.05,2.65,2.2);
  }
  // Ground floor: welcoming reception, guest lounge, full-capacity meeting suite.
  const g=floorY[0];
  partition(-16,2,-5,2,g,2.7,2.1); partition(-5,2,-5,11,g,2.7,1.7);
  rounded(3.8,1.05,1.05,0xb68a65,-11,.55,5.0);rounded(3.5,.12,.95,0xf2e7d8,-11,1.12,5.0);
  rounded(.9,.85,.45,0x294a55,-11,1.55,4.75);tag("RESEPSIONIS", -11,g+2.8,6.8,3.2);
  for(let i=0;i<3;i++){rounded(1.3,.42,.62,0x8f7666,-14+i*2.1,.42,8.1);rounded(1.3,.5,.12,0xb69c89,-14+i*2.1,.72,7.85);}
  tag("LOUNGE TAMU",-11,g+2.8,9.2,2.8);
  // Meeting room for the whole team plus CEO: 13 seats around one boardroom table.
  partition(5,-7,16,-7,g,2.7,2.0);partition(5,-7,5,10,g,2.7,1.8);partition(16,-7,16,10,g,2.7,1.8);
  rounded(6.2,.18,2.4,0x8c6548,10.5,.95,1.2);rounded(5.8,.06,2.1,0xd9b894,10.5,1.08,1.2);
  rounded(10.2,.035,12,0x718995,10.5,g+.04,1.2);
  rounded(1.1,.12,.9,0x8b654b,6.2,.38,7.7);rounded(.55,.12,.55,0xb89a78,6.2,.5,7.7);
  for(let i=0;i<13;i++){const a=i/13*Math.PI*2,x=10.5+Math.cos(a)*4.1,z=1.2+Math.sin(a)*1.75;
    cyl(.38,.38,.48,i%2?0x536c7b:0x657f8b,x,.35,z);rounded(.72,.78,.16,0x405866,x,.82,z-Math.sin(a)*.22);}
  rounded(3.6,1.9,.12,0x172b35,10.5,2.0,-6.65);rounded(3.25,1.55,.04,0x7fc1d0,10.5,2.0,-6.56);tag("RUANG RAPAT · 13 KURSI",10.5,g+3.05,-6.2,3.7);
  // Musholla and wudhu are adjacent, with no trees or outdoor props inside.
  partition(-16,-10,-7,-10,g,2.7,1.5);partition(-7,-10,-7,-1,g,2.7,1.5);
  rounded(7.8,.08,7.8,0x438267,-11.5,.06,-5.5);
  rounded(9.5,.035,8.5,0xc7b79f,-11,g+.035,5.5);
  rounded(11.6,.035,8.8,0xbda68e,9.5,floorY[2]+.035,-4.5);
  rounded(12.4,.035,9.8,0x9aaca2,-9.5,floorY[2]+.035,-4.5);
  for(let i=0;i<5;i++){rounded(1.1,.025,.55,i%2?0xd7c69e:0xf0e2c6,-13.5+(i%3)*1.4,.13,-7.5+Math.floor(i/3)*1.4);}
  tag("MUSHOLLA",-11.5,g+2.85,-9.1,2.6);
  partition(-6.6,-10,-1.2,-10,g,2.7,1.2);partition(-1.2,-10,-1.2,-1,g,2.7,1.2);
  rounded(4.9,.08,7.8,0xd7e5e7,-3.9,.06,-5.5);
  for(let i=0;i<3;i++){cyl(.24,.24,.9,0xf4f5f2,-5.6+i*1.5,.55,-7.8);cyl(.28,.28,.1,0x79b9c6,-5.6+i*1.5,1.03,-7.8);}
  tag("WUDHU",-3.9,g+2.85,-9.1,2.0);
  // Dedicated server room and café/pantry stay on the ground floor, outside circulation.
  partition(-10,5,-1,5,g,2.6,1.2);partition(-10,5,-10,11,g,2.6,1.2);partition(-1,5,-1,11,g,2.6,1.2);
  for(let i=0;i<4;i++){rounded(.9,2.1,.72,0x293a45,-8.9+i*2.1,.0+1.05,8.2);for(let j=0;j<3;j++)rounded(.62,.08,.04,[0x65c8d8,0x7fc49a,0xe8bd70][j],-8.9+i*2.1,1.45+j*.2,7.82);}
  tag("RUANG SERVER",-5.5,g+2.75,10.3,2.6);
  partition(-.5,5,4.5,5,g,2.6,1.2);
  rounded(4.0,1.0,.85,0x9b7254,1.8,.5,8.2);rounded(4.1,.1,.9,0xf0e3d4,1.8,1.05,8.2);
  for(let i=0;i<3;i++){cyl(.24,.24,.55,0x536b75,.5+i*1.3,.28,6.8);rounded(.6,.12,.6,0xc6a27e,.5+i*1.3,.6,6.8);}
  tag("KAFE & PANTRY",1.8,g+2.75,10.3,2.5);
  // Bathrooms on every occupied floor, grouped beside the lift core.
  for(const y of floorY){partition(4,5,8,5,y,2.55,1.0);rounded(3.6,.08,3.8,0xdce4e2,6,y+.04,7.6);tag("TOILET",-6+12,y+2.65,9.1,1.8);
    for(let i=0;i<2;i++){rounded(.9,1.05,.9,0xf7f7f2,5.1+i*1.7,y+.55,7.6);cyl(.22,.22,.42,0xe7eeec,5.55+i*1.7,y+1.15,7.2);}
  }
  // Floor 1 (y=4.25): separate work suites with glass fronts and clear circulation.
  const f1=floorY[1];
  const suites=[{x:-11,z:-5,w:10,n:"RISET & PENGEMBANGAN",c:0x9fbaa8},{x:0,z:-5,w:10,n:"STUDIO PRODUKSI",c:0xd7b58e},{x:11,z:-5,w:10,n:"QUALITY CONTROL",c:0x9bbdca}];
  suites.forEach(s=>{partition(s.x-s.w/2,s.z+6,s.x+s.w/2,s.z+6,f1,2.65,1.8);partition(s.x-s.w/2,s.z-6,s.x-s.w/2,s.z+6,f1,2.65,1.6);partition(s.x+s.w/2,s.z-6,s.x+s.w/2,s.z+6,f1,2.65,1.6);
    rounded(s.w-.4,.035,11.4,s.c,s.x,f1+.035,s.z);tag(s.n,s.x,f1+3.0,s.z+4.8,3.4);});
  // Floor 2 (y=8.5): leadership, coordination, archive and analytics rooms.
  const f2=floorY[2];
  partition(-16,0,-3,0,f2,2.7,1.8);partition(-3,0,-3,11,f2,2.7,1.5);
  partition(3,-10,16,-10,f2,2.7,1.8);partition(3,-10,3,1,f2,2.7,1.5);partition(16,-10,16,1,f2,2.7,1.5);
  rounded(12.4,.035,9.8,0xd8c6b2,9.5,floorY[2]+.035,-4.5);tag("RUANG CEO",9.5,f2+3.0,-8.7,2.6);
  tag("KOORDINASI",-9.5,f2+3.0,-8.7,2.6);tag("ARSIP & ANALITIK",-9.5,f2+3.0,7.8,2.8);
  rounded(4.5,.12,1.6,0x75543e,10.5,f2+.95,-4.6);rounded(2.0,1.1,.08,0x1a2a33,10.5,f2+2.1,-8.9);
  // Open rooftop: garden, flowers, pool, sun loungers; no enclosing roof.
  const roof=floorY[2]+4.25;
  rounded(8,.28,5.8,0x61c4d7,8,roof+.08,-4.5,scene,{transparent:true,opacity:.72,roughness:.2});
  for(let i=0;i<12;i++){const x=-14+(i%6)*2.2,z=4.5+Math.floor(i/6)*2.0;
    cyl(.28,.24,.35,0xb77b58,x,roof+.24,z);sphere(.22,i%3?0x5b9d62:0xe7a6b7,x,roof+.68,z,scene,[1,1.4,1]);}
  for(let i=0;i<5;i++){rounded(1.9,.38,.72,0xd6b89b,-12+i*2.4,roof+.3,9.3);rounded(1.9,.42,.12,0x9c7e68,-12+i*2.4,roof+.55,9.0);}
  rounded(3.2,.95,.8,0x9b7254,0,roof+.48,9.2);rounded(3.25,.1,.9,0xf0e3d4,0,roof+1.0,9.2);tag("ROOFTOP CAFÉ",0,roof+2.4,8.2,2.4);
  tag("ROOFTOP GARDEN · OPEN AIR",0,roof+2.6,10.5,3.7);
  // Trees and planters stay outside the prayer hall.
  for(const [x,z] of [[-19,-10],[19,-10],[-19,10],[19,10]]){cyl(.18,.25,1.2,0x8b674c,x,.6,z);sphere(.9,0x5b8d58,x,1.8,z,scene,[1.1,1.2,1]);}
  // Workstations follow the room plan: three per department on floor 2,
  // two coordination/administration desks on floor 3, and the CEO desk in the
  // separate executive suite on floor 3. Each tuple is [x, z, rotationY, floorY].
  const WK=[],SC=[],POS=[];
  const seats=[
    // Riset & Pengembangan: west glass suite.
    [-14,-5,0,f1],[-11,-5,0,f1],[-8,-5,0,f1],
    // Studio Produksi: central glass suite.
    [-3,-5,0,f1],[0,-5,0,f1],[3,-5,0,f1],
    // Quality Control: east glass suite.
    [8,-5,0,f1],[11,-5,0,f1],[14,-5,0,f1],
    // Coordination and archive/analytics: upper floor, outside the CEO suite.
    [-12,4,Math.PI,f2],[-7,4,Math.PI,f2],
    // CEO: dedicated executive room on the upper floor.
    [10,-4,Math.PI,f2]
  ];
  const wood=mat(0xb38b66,{roughness:.58}),dark=mat(0x34444d,{roughness:.42}),screenMat=mat(0x1a2a33,{roughness:.25});
  seats.slice(0,Math.min(avatarCount,12)).forEach(([x,z,rot,y],i)=>{
    const desk=new THREE.Group();desk.position.set(x,y,z);desk.rotation.y=rot;scene.add(desk);
    rounded(2.15,.13,1.25,0xb38b66,0,.88,.45,desk);
    for(const dx of [-.9,.9])for(const dz of [-.05,.95])rounded(.09,.86,.09,0x647982,dx,.43,dz,desk);
    rounded(.65,.28,.62,0x87684e,0,.66,.48,desk);rounded(.38,.035,.025,0xd7b98f,0,.67,.795,desk);
    rounded(1.08,.72,.08,0x24343e,0,1.55,.94,desk);rounded(.96,.58,.025,0x70b6c5,0,1.55,.895,desk);
    cyl(.055,.07,.24,0x87969b,0,1.17,.94,desk);rounded(.38,.035,.22,0x34444d,0,1.02,.94,desk);
    rounded(.78,.045,.28,0x303b42,0,1.0,.18,desk);
    for(let row=0;row<3;row++)for(let col=0;col<10;col++)rounded(.045,.012,.035,0x9aa7aa,-.34+col*.075,.972,.09+row*.065,desk);
    rounded(.72,.16,.68,0x425a66,0,.47,-.62,desk);rounded(.72,.7,.15,0x526b78,0,.86,-.9,desk);
    cyl(.07,.07,.38,0x8b989d,0,.2,-.62,desk);
    rounded(.42,.025,.28,0x45535a,.52,.965,.18,desk);
    sphere(.075,0xb8c1c3,.55,1.02,.18,desk,[.7,.45,1]);
    rounded(.34,.025,.25,0xe6dcc9,-.68,.965,.18,desk);
    for(let line=0;line<3;line++)rounded(.25,.006,.009,0xb6a58d,-.68,.981,.1+line*.055,desk);
    cyl(.09,.11,.18,0x6d9a87,.82,.98,.12,desk);
    sphere(.16,0x5b9865,.82,1.18,.12,desk,[1,1.2,1]);
    sphere(.13,0x6da875,.72,1.15,.16,desk,[1,1.1,1]);
    cyl(.055,.065,.16,0xc58d55,-.86,.99,.45,desk);
    for(let pen=0;pen<3;pen++)cyl(.009,.009,.18,[0x3f5c78,0x9b5d55,0x547d64][pen],-.9+pen*.035,1.16,.45,desk);
    const scr=new THREE.Mesh(new THREE.PlaneGeometry(.94,.54),mat([0x6ec5d6,0xe8b96d,0x7fb59a,0x8f9ed0][i%4],{emissive:[0x6ec5d6,0xe8b96d,0x7fb59a,0x8f9ed0][i%4],emissiveIntensity:.14}));
    scr.position.set(0,1.55,.99);scr.rotation.y=Math.PI;desk.add(scr);SC.push(scr);
    const chairBase=new THREE.Group();chairBase.position.set(0,.08,-.62);desk.add(chairBase);
    for(let spoke=0;spoke<5;spoke++){const a=spoke/5*Math.PI*2;rounded(.28,.045,.055,0x64757b,Math.cos(a)*.24,0,Math.sin(a)*.24,chairBase);cyl(.045,.045,.075,0x303c42,Math.cos(a)*.48,.015,Math.sin(a)*.48,chairBase);}
    const seatOffset=new THREE.Vector3(0,0,-.92).applyAxisAngle(new THREE.Vector3(0,1,0),rot);
    const monitorOffset=new THREE.Vector3(0,1.6,.95).applyAxisAngle(new THREE.Vector3(0,1,0),rot);
    WK.push([x+seatOffset.x,z+seatOffset.z,rot,y]);
    POS.push(new THREE.Vector3(x+monitorOffset.x,y+monitorOffset.y,z+monitorOffset.z));
  });
  const PR=Array.from({length:avatarCount},(_,i)=>[MX-1+(i%6)*.75,-5+Math.floor(i/6)*1.2]);
  const IMAM=[MX-2.2,-5];
  const meetingSeats=Array.from({length:13},(_,i)=>{const a=i/13*Math.PI*2;return [10.5+Math.cos(a)*4.1,1.2+Math.sin(a)*1.75,Math.atan2(-Math.cos(a),-Math.sin(a))]});
  const RS=Object.fromEntries(Array.from({length:12},(_,i)=>[i,meetingSeats[i]]));
  return {MX,PR,IMAM,RS,WK,POS,SC,levels:floorY,roofY:roof};
}
