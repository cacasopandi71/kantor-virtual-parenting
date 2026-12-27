import React from "react";
import { AbsoluteFill, Audio, Sequence, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";

type Scene = { label: string; caption: string; illustration: "choose" | "practice" | "help" | "praise" };
type Cue = { text: string; startFrame: number; durationFrames: number };
export type IllustratedPilotProps = { title: string; audio: string; scenes: Scene[]; sceneDurationFrames: number; cues: Cue[] };

const palette = { ink: "#183D35", cream: "#FFF9EF", green: "#DDECE2", orange: "#D98252", blue: "#A8C8D8", skin: "#C98F6C", dark: "#36564B" };

const Person: React.FC<{ x:number; y:number; scale?:number; shirt:string; arm:number; frame:number }> = ({x,y,scale=1,shirt,arm,frame}) => {
  const bob = Math.sin((frame / 18) + x) * 4;
  return <g transform={`translate(${x} ${y+bob}) scale(${scale})`}>
    <circle cx="0" cy="-94" r="34" fill={palette.skin}/>
    <path d="M-34 -102 Q-32 -143 2 -135 Q35 -132 35 -100 Q13 -119 -8 -116 Q-23 -112 -34 -102" fill={palette.dark}/>
    <rect x="-45" y="-54" width="90" height="112" rx="30" fill={shirt}/>
    <path d={arm===1?"M-35 -34 Q-75 -2 -80 28":"M-35 -34 Q-58 2 -38 32"} stroke={palette.skin} strokeWidth="18" fill="none" strokeLinecap="round"/>
    <path d={arm===1?"M35 -34 Q72 -2 74 24":"M35 -34 Q56 1 42 30"} stroke={palette.skin} strokeWidth="18" fill="none" strokeLinecap="round"/>
    <path d="M-25 54 L-28 112 M25 54 L28 112" stroke={palette.dark} strokeWidth="22" strokeLinecap="round"/>
    <circle cx="-12" cy="-93" r="3" fill={palette.ink}/><circle cx="12" cy="-93" r="3" fill={palette.ink}/>
    <path d="M-8 -76 Q0 -69 8 -76" stroke="#7D4A3A" strokeWidth="3" fill="none" strokeLinecap="round"/>
  </g>;
};

const Illustration: React.FC<{kind:Scene["illustration"];frame:number}> = ({kind,frame}) => {
  const lift = Math.sin(frame/22)*7;
  return <svg viewBox="0 0 900 620" width="100%" height="100%" role="img" aria-label="Ilustrasi animasi orang tua dan anak belajar mandiri">
    <defs><linearGradient id="room" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#F8E8D4"/><stop offset="1" stopColor="#DDECE2"/></linearGradient></defs>
    <rect x="24" y="24" width="852" height="572" rx="54" fill="url(#room)"/>
    <circle cx="735" cy="125" r="48" fill="#F2C27C" opacity=".85"/>
    <path d="M80 490 Q450 455 820 490 L820 550 L80 550Z" fill="#C5D8C9"/>
    <path d="M110 115 L110 380 M110 115 L310 115 M310 115 L310 380" stroke="#B8A28B" strokeWidth="14" strokeLinecap="round"/>
    <path d="M132 145 L288 145 L288 350 L132 350Z" fill="#FFFDF7" opacity=".75"/>
    {kind==="choose" && <g>
      <Person x={300} y={420} scale={1.0} shirt={palette.blue} arm={1} frame={frame}/>
      <Person x={565} y={420} scale={.82} shirt={palette.orange} arm={0} frame={frame}/>
      <g transform={`translate(455 ${275+lift})`}><path d="M-42 -62 L42 -62 L54 60 L-54 60Z" fill="#E5B56F" stroke="#A96D45" strokeWidth="8"/><path d="M-30 -52 L0 -30 L30 -52" fill="none" stroke="#A96D45" strokeWidth="8"/></g>
      <path d="M440 200 Q455 175 470 200" stroke={palette.orange} strokeWidth="8" fill="none" strokeLinecap="round"/>
    </g>}
    {kind==="practice" && <g>
      <Person x={345} y={425} scale={.94} shirt={palette.blue} arm={1} frame={frame}/>
      <g transform={`translate(570 ${350+lift})`}><path d="M-75 -70 Q0 -110 75 -70 L62 70 L-62 70Z" fill="#E7B36D" stroke="#B77A47" strokeWidth="8"/><path d="M-34 -65 L-34 60 M34 -65 L34 60" stroke="#FFF2D7" strokeWidth="8"/></g>
      <path d="M450 215 L495 175 L540 215" stroke={palette.orange} strokeWidth="10" fill="none" strokeLinecap="round"/>
    </g>}
    {kind==="help" && <g>
      <Person x={350} y={425} scale={.9} shirt={palette.blue} arm={1} frame={frame}/>
      <Person x={565} y={425} scale={.86} shirt={palette.orange} arm={1} frame={frame}/>
      <path d="M430 250 Q450 215 470 250" stroke={palette.orange} strokeWidth="9" fill="none" strokeLinecap="round"/>
      <circle cx="450" cy="205" r="28" fill="#FFFDF7" stroke="#D98252" strokeWidth="8"/><path d="M450 188 L450 222 M433 205 L467 205" stroke="#D98252" strokeWidth="7" strokeLinecap="round"/>
    </g>}
    {kind==="praise" && <g>
      <Person x={345} y={425} scale={.92} shirt={palette.blue} arm={1} frame={frame}/>
      <Person x={560} y={425} scale={.86} shirt={palette.orange} arm={1} frame={frame}/>
      {[-1,0,1].map((n)=><path key={n} d={`M${450+n*70} ${190+Math.sin(frame/10+n)*10} l12 -22 l12 22 l-12 22Z`} fill={n===0?"#E5A94F":"#D98252"}/>)}
      <path d="M420 260 Q450 290 480 260" stroke={palette.orange} strokeWidth="10" fill="none" strokeLinecap="round"/>
    </g>}
  </svg>;
};

const PilotScene: React.FC<{scene:Scene;index:number;duration:number}> = ({scene,index,duration}) => {
  const frame=useCurrentFrame(); const {fps}=useVideoConfig();
  const enter=spring({frame,fps,config:{damping:18,stiffness:75}});
  const opacity=interpolate(frame,[0,12,duration-12,duration],[0,1,1,0],{extrapolateLeft:"clamp",extrapolateRight:"clamp"});
  return <AbsoluteFill style={{background:palette.cream,justifyContent:"center",alignItems:"center",padding:"100px 72px",opacity}}>
    <div style={{position:"absolute",top:88,left:80,right:80,display:"flex",justifyContent:"space-between",alignItems:"center"}}>
      <div style={{fontSize:25,fontWeight:900,letterSpacing:5,color:palette.dark}}>ALBIRUNI STUDIO</div>
      <div style={{fontSize:22,fontWeight:800,color:palette.orange}}>LANGKAH {String(index+1).padStart(2,"0")}</div>
    </div>
    <div style={{width:"100%",height:650,transform:`translateY(${interpolate(enter,[0,1],[45,0])}px) scale(${interpolate(enter,[0,1],[.96,1])})`}}>
      <Illustration kind={scene.illustration} frame={frame}/>
    </div>
    <div style={{width:"100%",marginTop:36,background:"#FFFFFF",borderRadius:34,padding:"38px 42px",boxShadow:"0 18px 48px rgba(24,61,53,.12)"}}>
      <div style={{fontSize:44,lineHeight:1.08,fontWeight:900,color:palette.ink}}>{scene.label}</div>
      <div style={{fontSize:29,lineHeight:1.3,color:palette.dark,marginTop:18}}>{scene.caption}</div>
    </div>
    <div style={{position:"absolute",bottom:70,left:80,right:80,height:9,background:"#D7E3D9",borderRadius:20,overflow:"hidden"}}>
      <div style={{height:"100%",width:`${((index+1)/4)*100}%`,background:palette.orange,borderRadius:20}}/>
    </div>
  </AbsoluteFill>;
};

export const ParentingIllustratedShort: React.FC<IllustratedPilotProps> = ({title,audio,scenes,sceneDurationFrames,cues}) => {
  const frame=useCurrentFrame();
  const duration=Math.max(1,scenes.length*sceneDurationFrames);
  return <AbsoluteFill style={{background:palette.cream,fontFamily:"Arial, sans-serif"}}>
    <Audio src={staticFile(audio)} volume={1}/>
    {scenes.map((scene,index)=><Sequence key={scene.illustration} from={index*sceneDurationFrames} durationInFrames={sceneDurationFrames}>
      <PilotScene scene={scene} index={index} duration={sceneDurationFrames}/>
    </Sequence>)}
    <AbsoluteFill style={{justifyContent:"flex-end",alignItems:"center",padding:"0 90px 155px",pointerEvents:"none"}}>
      {cues.map((cue,index)=><Sequence key={index} from={cue.startFrame} durationInFrames={cue.durationFrames} layout="none">
        <div style={{background:"rgba(20,42,36,.88)",color:"white",fontSize:34,fontWeight:800,lineHeight:1.2,textAlign:"center",padding:"18px 30px",borderRadius:20,maxWidth:900}}>{cue.text}</div>
      </Sequence>)}
    </AbsoluteFill>
    <div style={{position:"absolute",top:22,left:0,right:0,textAlign:"center",fontSize:1,color:"transparent"}}>{title} • {duration}</div>
  </AbsoluteFill>;
};
