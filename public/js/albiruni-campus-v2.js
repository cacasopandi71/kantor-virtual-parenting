/**
 * Albiruni Studio — new architectural set, v2.
 * A clean-sheet three-level campus: offset wings around a daylight atrium,
 * quieter glass work suites, a guest ground floor and an open-air roof garden.
 * Kept the legacy return contract so public and CEO views can migrate together.
 */
export function buildModernOffice({ THREE, scene, box, label, avatarCount = 12 } = {}) {
  if (!THREE || !scene || !box || !label) throw new TypeError("Three.js scene adapters are required");
  const levels = [0, 4.4, 8.8], roofY = 13.2;
  const mat = (color, options = {}) => new THREE.MeshStandardMaterial({ color, roughness: .64, metalness: .04, ...options });
  const mesh = (w,h,d,color,x,y,z,parent=scene,options={}) => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(w,h,d),mat(color,options));
    m.position.set(x,y,z); m.castShadow=true; m.receiveShadow=true; parent.add(m); return m;
  };
  const sphere = (r,color,x,y,z,scale=[1,1,1]) => {
    const m = new THREE.Mesh(new THREE.SphereGeometry(r,18,14),mat(color));
    m.position.set(x,y,z);m.scale.set(...scale);m.castShadow=true;scene.add(m);return m;
  };
  const cyl = (r1,r2,h,color,x,y,z) => {
    const m = new THREE.Mesh(new THREE.CylinderGeometry(r1,r2,h,20),mat(color));
    m.position.set(x,y,z);m.castShadow=true;m.receiveShadow=true;scene.add(m);return m;
  };
  const tag=(name,x,y,z,w=2.8)=>label(name,null,x,y,z,w);
  const glass=(w,h,d,x,y,z)=>mesh(w,h,d,0x9ed1dc,x,y,z,scene,{transparent:true,opacity:.32,roughness:.16,metalness:.06,depthWrite:false});
  const partition=(x1,z1,x2,z2,y,height=2.8,doorAt=null)=>{
    const horizontal=Math.abs(z2-z1)<.001,rawLen=horizontal?Math.abs(x2-x1):Math.abs(z2-z1);
    // Lap wall ends by half a wall thickness so perpendicular partitions meet without visible gaps.
    const cornerLap=.12,len=rawLen+cornerLap,midX=(x1+x2)/2,midZ=(z1+z2)/2;
    const frame=0x526a73,gap=doorAt==null?0:1.35;
    // Continuous partition: a durable opaque lower panel with clear upper glazing.
    // Every segment laps at corners; door openings remain deliberate, not accidental gaps.
    const wallPiece=(span,cx,cz)=>{
      const baseH=.92,upperH=height-baseH,post=.10;
      if(horizontal){
        mesh(span,baseH,.14,frame,cx,y+baseH/2,cz);
        glass(Math.max(.1,span-.06),upperH-.08,.045,cx,y+baseH+upperH/2,cz);
        mesh(span,.10,.16,frame,cx,y+height-.05,cz);
        for(const end of [-1,1])mesh(post,upperH,.15,frame,cx+end*(span/2-post/2),y+baseH+upperH/2,cz);
      }else{
        mesh(.14,baseH,span,frame,cx,y+baseH/2,cz);
        glass(.045,upperH-.08,Math.max(.1,span-.06),cx,y+baseH+upperH/2,cz);
        mesh(.16,.10,span,frame,cx,y+height-.05,cz);
        for(const end of [-1,1])mesh(.15,upperH,post,frame,cx,y+baseH+upperH/2,cz+end*(span/2-post/2));
      }
    };
    if(gap&&gap<rawLen){
      const side=(rawLen-gap)/2+cornerLap/2;
      if(horizontal){
        wallPiece(side,midX-(gap+side)/2,z1);
        wallPiece(side,midX+(gap+side)/2,z1);
      }else{
        wallPiece(side,x1,midZ-(gap+side)/2);
        wallPiece(side,x1,midZ+(gap+side)/2);
      }
      const door=mesh(horizontal?gap:.075,height-.12,horizontal?.075:gap,0x8fc4cf,horizontal?midX:x1,y+(height-.12)/2,horizontal?z1:midZ,scene,{transparent:true,opacity:.3,roughness:.16});
      door.material.side=THREE.DoubleSide;
    }else wallPiece(len,midX,midZ);
  };
  const floor=(y,color=0xe8e6df)=>{
    if(y===levels[0]) mesh(38,.22,27,color,0,y-.13,0);
    else { mesh(17,.22,27,color,-10.5,y-.13,0); mesh(17,.22,27,color,10.5,y-.13,0); }
  };
  const roomLight=(x,y,z)=>{mesh(2.2,.08,.42,0xf4ead1,x,y,z,scene,{emissive:0xf4d8a0,emissiveIntensity:.18});};
  const plant=(x,y,z)=>{cyl(.28,.22,.48,0x9b765d,x,y+.24,z);cyl(.19,.19,.035,0x493a30,x,y+.49,z);for(let i=0;i<5;i++){const a=i*Math.PI*2/5;sphere(.18,0x4f8b62,x+Math.cos(a)*.18,y+.83+(i%2)*.08,z+Math.sin(a)*.18,[.7,1.6,.7]);}};
  // A broad ground-floor plinth and a recessed central daylight court.
  floor(levels[0],0xd9d8d1);
  mesh(37,.22,1.2,0x3d5962,0,levels[0]+.02,-13);
  mesh(38,.16,1.2,0x3d5962,0,levels[0]+.02,13);
  mesh(1,.16,25,0x3d5962,-18.5,levels[0]+.02,0);
  mesh(1,.16,25,0x3d5962,18.5,levels[0]+.02,0);
  // Atrium skylight void is left open through all levels.
  mesh(8,.12,7,0x9ab7b9,0,levels[0]+.02,0);
  mesh(7.2,.05,6.2,0x315b61,0,.02,0);
  mesh(6.5,.035,5.5,0x7fc5ca,0,.06,0,scene,{transparent:true,opacity:.22});
  // Ground floor: front lobby, guest lounge, full-capacity boardroom and facilities.
  partition(-17,-8,-5,-8,levels[0],2.9,4);
  partition(-5,-8,-5,11,levels[0],2.9,2);
  mesh(5.2,1.05,1.1,0x8c6549,-11,.52,5.4);mesh(5.25,.08,1.15,0xe8d9c6,-11,1.08,5.4);
  mesh(.9,.85,.42,0x243a43,-11,1.6,5.05);tag("PENERIMAAN",-11,3.1,6.7,2.8);
  for(let i=0;i<3;i++){mesh(1.45,.42,.7,0x806d62,-15+i*2.1,.35,9.1);mesh(1.45,.5,.14,0xb49a84,-15+i*2.1,.72,8.8);}
  tag("LOUNGE TAMU",-12,3.05,10.2,2.8);
  partition(5,-8,17,-8,levels[0],2.9,1.8);partition(5,-8,5,11,levels[0],2.9,1.8);partition(17,-8,17,11,levels[0],2.9,1.8);
  mesh(6.2,.16,2.4,0x7c5942,11,.94,1.2);mesh(6,.045,2.2,0xc7a887,11,1.05,1.2);
  for(let i=0;i<13;i++){const a=i/13*Math.PI*2,x=11+Math.cos(a)*4.1,z=1.2+Math.sin(a)*1.8;cyl(.34,.34,.48,i%2?0x425e6b:0x637e86,x,.34,z);mesh(.68,.75,.14,0x344c56,x,.78,z-Math.sin(a)*.18);}
  mesh(3.8,2,.12,0x1d3038,11,2.1,-6.55);mesh(3.55,1.72,.035,0x77bac5,11,2.1,-6.48);tag("BOARDROOM · 13 KURSI",11,3.5,-6.2,3.9);
  // Prayer room and wudhu are adjacent; all greenery remains outside.
  partition(-17,-11,-8,-11,levels[0],2.8,1.3);partition(-8,-11,-8,-1,levels[0],2.8,1.3);
  mesh(8.4,.08,8.8,0x9a866b,-12.5,.05,-6.3);tag("MUSHOLLA",-12.5,3.05,-10.1,2.5);
  partition(-7.8,-11,-2,-11,levels[0],2.8,1.3);partition(-2,-11,-2,-1,levels[0],2.8,1.3);
  mesh(5.4,.08,8.8,0xb8d3d2,-4.9,.05,-6.3);tag("WUDHU",-4.9,3.05,-10.1,2);
  for(let i=0;i<3;i++){cyl(.25,.25,.85,0xe7eeee,-6.5+i*1.55,.52,-8.9);cyl(.29,.29,.09,0x65aeb9,-6.5+i*1.55,1.0,-8.9);}
  // Service wing: server room and café, separated from the main circulation route.
  partition(-9,4,-1,4,levels[0],2.65,1.1);partition(-9,4,-9,11,levels[0],2.65,1.1);partition(-1,4,-1,11,levels[0],2.65,1.1);
  for(let i=0;i<4;i++){mesh(.92,2.1,.72,0x263c48,-8+i*1.8,1.05,8.2);for(let j=0;j<3;j++)mesh(.64,.06,.04,[0x63c7d5,0x7bc49a,0xe6b96b][j],-8+i*1.8,1.45+j*.2,7.82);}
  tag("RUANG SERVER",-5,3.0,10.1,2.5);
  partition(0,4,4.5,4,levels[0],2.65,1.1);mesh(3.8,1,.85,0x9b7659,2.1,.5,8.3);mesh(3.9,.1,.9,0xf0e4d5,2.1,1.05,8.3);tag("KAFE & PANTRY",2.1,3.0,10.1,2.7);
  // A lift core and a sculptural open stair are aligned vertically.
  for(const y of levels){mesh(2.8,3.45,.18,0x506b75,5.65,y+1.72,4.5);glass(1.8,2.9,.06,5.65,y+1.72,4.6);tag("LIFT",5.65,y+3.15,4.6,1.2);}
  // Parametric U-switchback stair beside the lift.
  // Both flights share one tread/riser schedule; supports and rails derive from the same endpoints.
  for(let level=0;level<3;level++){
    const stairPart=(...args)=>{const part=mesh(...args);part.userData.floorLevel=level+1;return part;};
    const y=levels[level],stairX=0,stairZ=0,flightWidth=.95,treadDepth=.30,pitch=.30,rise=.20,steps=10;
    const laneOffset=1.35,lowerX=stairX-laneOffset,upperX=stairX+laneOffset;
    const lowerStartZ=-1.35,upperStartZ=2.25,midLandingZ=1.80,upperLandingZ=-.90;
    const beamLength=Math.hypot((steps-1)*pitch,(steps-1)*rise);
    const incline=Math.atan2((steps-1)*rise,(steps-1)*pitch);
    for(let i=0;i<steps;i++){
      const lowerY=y+.10+i*rise,lowerZ=lowerStartZ+i*pitch;
      const upperY=y+2.14+i*rise,upperZ=upperStartZ-i*pitch;
      stairPart(flightWidth,.12,treadDepth,0xc4c7bf,lowerX,lowerY,lowerZ);
      stairPart(flightWidth,.12,treadDepth,0xc4c7bf,upperX,upperY,upperZ);
      if(i<steps-1){
        stairPart(flightWidth,rise,.055,0xaeb6b2,lowerX,lowerY+rise/2,lowerZ+pitch/2);
        stairPart(flightWidth,rise,.055,0xaeb6b2,upperX,upperY+rise/2,upperZ-pitch/2);
      }
    }
    // Four stringers frame two separated 0.95-unit flights; the 1.75-unit clear gap exposes the full U-turn from the cutaway camera.
    for(const x of [lowerX-flightWidth/2-.06,lowerX+flightWidth/2+.06]){
      const beam=stairPart(.12,.16,beamLength,0x71868a,x,y+1.0,0,scene);
      beam.rotation.x=-incline;
    }
    for(const x of [upperX-flightWidth/2-.06,upperX+flightWidth/2+.06]){
      const beam=stairPart(.12,.16,beamLength,0x71868a,x,y+3.04,0,scene);
      beam.rotation.x=incline;
    }
    // Landings meet the adjacent tread footprints exactly, without a second overlapping slab.
    stairPart(4.2,.12,.60,0xb8bdb6,stairX,y+2.02,midLandingZ);
    stairPart(3.4,.12,.60,0xb8bdb6,stairX,y+4.38,upperLandingZ);
    // A full-height transition riser closes the final rise into the upper landing.
    stairPart(4.2,.44,.07,0xaeb6b2,stairX,y+4.22,upperLandingZ+.30);
    const rail=(x,cy,cz,angle,direction)=>{
      const top=stairPart(.065,.065,beamLength,0x526b75,x,cy,cz);
      top.rotation.x=angle;
      for(let i=0;i<=6;i++){
        const t=i/6;
        const z=cz+direction*((steps-1)*pitch)*(t-.5);
        const yy=cy-Math.sin(angle)*(z-cz);
        stairPart(.045,.78,.045,0x78939a,x,yy-.39,z);
      }
    };
    for(const x of [lowerX-flightWidth/2-.02,lowerX+flightWidth/2+.02])rail(x,y+1.0,0,-incline,1);
    for(const x of [upperX-flightWidth/2-.02,upperX+flightWidth/2+.02])rail(x,y+3.04,0,incline,-1);
    tag("TANGGA TERBUKA",stairX,y+3.0,stairZ+2.5,2.4);
  }
  // Upper floor slabs, shifted wings, floor-to-ceiling glass and acoustic ceiling rafts.
  for(let level=1;level<3;level++){
    const y=levels[level];floor(y,level===1?0xe4e2db:0xdcded8);
    mesh(37,.14,.22,0x657d84,0,y+3.0,-13);mesh(37,.14,.22,0x657d84,0,y+3.0,13);
    for(let x=-16;x<=16;x+=4){glass(3.7,2.5,.06,x,y+1.65,-12.8);mesh(.055,2.65,.09,0x91a6a9,x+1.85,y+1.65,-12.75);}
    // Glass balustrades frame the atrium edge while preserving the open vertical void.
    // Align the atrium guardrails with the actual slab edges (the void is 4 units wide).
    for(const side of [-1,1]){
      mesh(.08,1.05,7,0x8eb8bf,side*1.95,y+.55,0,scene,{transparent:true,opacity:.42,roughness:.16});
      mesh(.08,.08,7,0x718e96,side*1.95,y+1.08,0);
    }
    for(const x of [-12,-6,6,12])roomLight(x,y+3.3,-3);
  }
  // Front elevation follows the uploaded cutaway reference at public/assets/exterior/exterior.jpg:
  // full-height glazing, a clear public entrance, warm timber fins and a readable studio sign.
  // Keep the glass translucent so the open-front 3D cutaway remains inspectable on mobile.
  for(const y of levels){
    const facadeY=y+1.48;
    mesh(4.0,2.72,.075,0x9ed1dc,-15,facadeY,13.18,scene,{transparent:true,opacity:.24,roughness:.16,metalness:.08,depthWrite:false});
    mesh(26.0,2.72,.075,0x9ed1dc,4,facadeY,13.18,scene,{transparent:true,opacity:.24,roughness:.16,metalness:.08,depthWrite:false});
    for(const x of [-17,-13,-9,-5,0,5,10,15,17]) mesh(.075,2.82,.11,0x718a8d,x,facadeY,13.16);
    // Warm horizontal slab edge and subtle soffit make the three storeys legible.
    mesh(34,.16,.22,0xd4d8d1,0,y+2.88,13.12);
    // Vertical timber fins on the west-facing corner echo the reference image.
    for(let i=0;i<13;i++){
      const z=-7.2+i*1.48;
      mesh(.13,2.68,.12,0x80583d,-17.22,y+1.43,z);
    }
  }
  // A recessed entrance portal and studio identity anchor the street-facing elevation.
  mesh(4.15,.16,.42,0x4c6268,-11,.08,13.28);
  mesh(3.7,2.58,.07,0x8fc4cf,-11,1.32,13.2,scene,{transparent:true,opacity:.3,roughness:.16,depthWrite:false});
  mesh(.12,2.72,.16,0x80583d,-13.05,1.42,13.18);
  mesh(.12,2.72,.16,0x80583d,-8.95,1.42,13.18);
  tag("ALBIRUNI STUDIO",-11,2.25,13.34,3.8);
  // A continuous forecourt supports the approach, planting beds and entrance path.
  mesh(38,.18,8.0,0x9ca69c,0,-.09,17.5);
  // Front garden beds and a pedestrian approach connect the entrance to the site.
  mesh(9,.08,2.0,0x879b78,-11,.05,15.1);
  for(let i=0;i<7;i++){
    const x=-14+i;
    cyl(.22,.18,.28,0x9b765d,x,.18,15.1);
    sphere(.18,i%3===0?0xe3a5b4:0x5b9865,x,.52,15.1,[.8,1.25,.8]);
  }
  mesh(3.0,.08,2.2,0xc5c8c0,-11,.04,17.1);

  // Floor 1: three independent teams in staggered wings, each with a glazed entrance.
  const y1=levels[1];
  // Three department suites share exact boundary coordinates: no one-unit wall gaps.
  // Each suite has a rear partition and a deliberate doorway; side walls meet at x=-5.5 and x=5.5.
  const suites=[{x:-11,z:-5,w:11,name:"RISET & PENGEMBANGAN",color:0xb8cbbd},{x:0,z:-5,w:11,name:"STUDIO PRODUKSI",color:0xcbbca8},{x:11,z:-5,w:11,name:"QUALITY CONTROL",color:0xb5cbd0}];
  suites.forEach(s=>{
    const left=s.x-s.w/2,right=s.x+s.w/2,front=s.z+6,back=s.z-6;
    partition(left,front,right,front,y1,2.8,1.6);
    partition(left,back,left,front,y1,2.8,1.5);
    partition(right,back,right,front,y1,2.8,1.5);
    partition(left,back,right,back,y1,2.8,1.6);
    mesh(s.w-.3,.045,11.5,s.color,s.x,y1+.04,s.z);
    tag(s.name,s.x,y1+3.15,s.z+4.6,3.7);
  });
  // Floor 2: executive suite, quiet collaboration and an archive/analytics studio.
  const y2=levels[2];
  partition(-17,-1,-3,-1,y2,2.8,1.6);partition(-3,-1,-3,11,y2,2.8,1.6);
  // A full-height divider gives archive/analytics its own enclosed zone while preserving a deliberate doorway to coordination.
  partition(-17,5.5,-3,5.5,y2,2.8,1.6);
  partition(3,-10,17,-10,y2,2.8,1.6);partition(3,-10,3,2,y2,2.8,1.6);partition(17,-10,17,2,y2,2.8,1.6);partition(3,2,17,2,y2,2.8,1.6);
  mesh(13,.045,11.5,0xd6c5b2,10,y2+.04,-4);tag("RUANG CEO",10,y2+3.2,-8.6,2.8);
  tag("KOORDINASI",-10,y2+3.2,-8.6,2.8);tag("ARSIP & ANALITIK",-10,y2+3.2,8.2,3.0);
  // Executive suite: CEO workstation, guest seating and a compact credenza.
  mesh(4.5,.12,1.6,0x75543e,10,y2+.95,-4.6);mesh(2,1.1,.08,0x1a2a33,10,y2+2.1,-8.8);
  mesh(1.35,.48,.72,0x6c7d7c,7.3,y2+.25,-1.1);mesh(1.35,.48,.72,0x6c7d7c,12.7,y2+.25,-1.1);
  mesh(2.7,.12,1.0,0x9b7659,10,y2+.52,-1.1);
  mesh(3.8,.9,.55,0x765b49,14.4,y2+.48,-7.7);mesh(3.5,.08,.48,0xc7ad8b,14.4,y2+.96,-7.7);
  // Executive visitor zone: rug, two additional lounge chairs, a coffee table and a low bookcase balance the open suite.
  mesh(6.8,.035,3.6,0xb9aa98,10,y2+.07,-1.9);
  for(const x of [6.2,13.8]){mesh(1.05,.18,.92,0x526b78,x,y2+.52,-2.0);mesh(1.05,.82,.16,0x647f87,x,y2+.96,-2.42);mesh(.12,.42,.92,0x647f87,x-0.48,y2+.76,-2.0);mesh(.12,.42,.92,0x647f87,x+0.48,y2+.76,-2.0);}
  mesh(2.0,.18,1.0,0x75543e,10,y2+.48,-1.95);mesh(2.0,.06,1.0,0xc9b79f,10,y2+.6,-1.95);
  mesh(2.6,1.55,.42,0x647b7d,4.5,y2+.78,-7.4);mesh(2.5,.06,.5,0xc3b49a,4.5,y2+1.58,-7.4);
  // Coordination suite: a shared collaboration table and wall display.
  mesh(4.8,.12,2.0,0x9b7659,-10,y2+.82,-5.8);
  for(const x of [-11.6,-8.4])for(const z of [-7.0,-4.6])mesh(.62,.82,.62,0x526b78,x,y2+.41,z);
  mesh(3.2,1.65,.08,0x1a2a33,-10,y2+2.05,-10.5);
  // Archive and analytics: labelled storage cabinets, filing drawers and a sorting counter.
  for(let i=0;i<5;i++){
    const x=-16+i*2.45;
    mesh(1.9,2.25,.62,0x647b7d,x,y2+1.125,10.0);
    for(let row=0;row<3;row++){
      mesh(1.65,.035,.04,0xc3b49a,x,y2+.55+row*.58,9.66);
      mesh(.14,.12,.045,0xd7c8ad,x+.62,y2+.55+row*.58,9.60);
    }
  }
  // Keep the archive sorting counter and analytics display inside the newly enclosed rear zone (z > 5.5).
  mesh(5.8,.12,1.4,0x9b7659,-10,y2+.82,8.0);
  mesh(2.8,.8,.08,0x253b43,-10,y2+1.7,6.2);
  // Rooftop is open sky, with a reflecting pool, garden beds and shaded seating.
  mesh(8,.24,5.8,0x55b6c9,8,roofY,-4.5,scene,{transparent:true,opacity:.7,roughness:.2});
  mesh(10,.18,1.2,0x9eaa9b,-9,roofY-.05,7);
  for(let i=0;i<16;i++){const x=-16+(i%8)*2.2,z=5.3+Math.floor(i/8)*1.5;cyl(.24,.2,.32,0x9c7659,x,roofY+.16,z);sphere(.2,i%4===0?0xe3a5b4:0x5b9865,x,roofY+.62,z,[.75,1.5,.75]);}
  for(let i=0;i<5;i++){mesh(1.8,.34,.72,0xd6b89b,-12+i*2.4,roofY+.28,9.2);mesh(1.8,.42,.12,0x9c7e68,-12+i*2.4,roofY+.5,8.9);}
  mesh(3.2,.95,.8,0x9b7254,0,roofY+.48,9.2);mesh(3.25,.1,.9,0xf0e3d4,0,roofY+1,9.2);tag("ROOFTOP LOUNGE",0,roofY+2.5,8.2,2.8);
  tag("OPEN-AIR GARDEN",0,roofY+2.8,10.5,3.0);
  for(const [x,z] of [[-19,-10],[19,-10],[-19,10],[19,10]]){cyl(.18,.25,1.2,0x8b674c,x,.6,z);sphere(.9,0x5b8d58,x,1.8,z,[1.1,1.2,1]);}
  plant(-16,levels[0],7);plant(16,levels[0],7);plant(-16,y1,5);plant(16,y1,5);plant(15,y2,7);
  // Room-aware employee desks: research (3), production (4), quality (3),
  // coordination (1) and the separate CEO suite (1). Tuples: [x,z,rotationY,floorY].
  const seats=[
    // Research & development: three desks in the west suite.
    [-14,-5,0,y1],[-11,-5,0,y1],[-8,-5,0,y1],
    // Production: four desks in the central suite.
    [-3,-5,0,y1],[-1,-5,0,y1],[1,-5,0,y1],[3,-5,0,y1],
    // Quality control: three desks in the east suite.
    [8,-5,0,y1],[11,-5,0,y1],[14,-5,0,y1],
    // Coordination on floor 3 and CEO in the independent executive suite.
    [-10,-5,Math.PI,y2],[10,-4,Math.PI,y2]
  ];
  const WK=[],POS=[],SC=[];
  const wood=mat(0x9b7659,{roughness:.56}),screen=mat(0x172b35,{roughness:.24});
  seats.slice(0,Math.min(avatarCount,12)).forEach(([x,z,rot,baseY],i)=>{
    const desk=new THREE.Group();desk.position.set(x,baseY,z);desk.rotation.y=rot;scene.add(desk);
    mesh(2.15,.12,1.2,0x9b7659,0,.88,.45,desk);
    for(const dx of [-.9,.9])for(const dz of [-.05,.95])mesh(.085,.84,.085,0x526a73,dx,.43,dz,desk);
    mesh(1.02,.68,.075,0x182a33,0,1.55,.94,desk);mesh(.94,.56,.025,0x69b7c5,0,1.55,.895,desk);
    mesh(.14,.24,.12,0x526a73,0,1.17,.94,desk);mesh(.42,.04,.25,0x34444d,0,1.02,.94,desk);
    // Ergonomic chair and a restrained accessory cluster.
    mesh(.76,.16,.66,0x425a66,0,.47,-.62,desk);mesh(.74,.72,.14,0x526b78,0,.86,-.9,desk);
    mesh(.07,.38,.07,0x89979b,0,.2,-.62,desk);
    // Five-spoke rolling base, paired arm supports and padded arm caps improve chair ergonomics.
    for(let spoke=0;spoke<5;spoke++){
      const angle=spoke*Math.PI*2/5;
      const leg=mesh(.46,.055,.075,0x89979b,Math.sin(angle)*.22,.075,-.62+Math.cos(angle)*.22,desk);
      leg.rotation.y=-angle;
      mesh(.11,.085,.11,0x263942,Math.sin(angle)*.43,.045,-.62+Math.cos(angle)*.43,desk);
    }
    for(const side of [-1,1]){
      mesh(.055,.34,.055,0x89979b,side*.43,.65,-.68,desk);
      mesh(.16,.055,.34,0x425a66,side*.43,.82,-.68,desk);
    }
    mesh(.36,.035,.24,0xe5dccb,-.64,.97,.16,desk);
    mesh(.4,.035,.25,0x34444d,.5,.97,.16,desk);
    // A compact keyboard, under-desk drawer and warm task lamp make each station read as a usable workspace.
    mesh(.66,.035,.22,0x263942,0,.97,.48,desk);
    for(let key=0;key<8;key++)mesh(.052,.018,.035,0xc4d0ce,-.27+(key%4)*.18,.995,.43+Math.floor(key/4)*.075,desk);
    mesh(.48,.22,.42,0x6f6257,.68,.69,.46,desk);
    mesh(.22,.035,.22,0x9b7659,-.72,.98,.34,desk);
    mesh(.045,.34,.045,0x6d7e80,-.72,1.15,.34,desk);
    mesh(.3,.12,.22,0xe8d8b7,-.72,1.37,.34,desk, {emissive:0xf4d89b,emissiveIntensity:.22,roughness:.38});
    const display=new THREE.Mesh(new THREE.PlaneGeometry(.9,.52),new THREE.MeshStandardMaterial({color:[0x6ec5d6,0xe8b96d,0x7fb59a,0x8f9ed0][i%4],emissive:[0x6ec5d6,0xe8b96d,0x7fb59a,0x8f9ed0][i%4],emissiveIntensity:.13}));
    display.position.set(0,1.55,.99);display.rotation.y=Math.PI;desk.add(display);SC.push(display);
    const seatOffset=new THREE.Vector3(0,0,-.92).applyAxisAngle(new THREE.Vector3(0,1,0),rot);
    const monitorOffset=new THREE.Vector3(0,1.6,.95).applyAxisAngle(new THREE.Vector3(0,1,0),rot);
    WK.push([x+seatOffset.x,z+seatOffset.z,rot,baseY]);
    POS.push(new THREE.Vector3(x+monitorOffset.x,baseY+monitorOffset.y,z+monitorOffset.z));
  });
  const MX=-13,PR=Array.from({length:avatarCount},(_,i)=>[MX-1+(i%6)*.75,-5+Math.floor(i/6)*1.2]);
  const IMAM=[MX-2.2,-5];
  const RS=Object.fromEntries(Array.from({length:12},(_,i)=>[i,[10+(i%4)*.5,1.2+Math.floor(i/4)*.5,0]]));
  return {MX,PR,IMAM,RS,WK,POS,SC,levels,roofY};
}
