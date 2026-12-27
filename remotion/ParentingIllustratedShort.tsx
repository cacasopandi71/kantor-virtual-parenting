import React from "react";
import { AbsoluteFill, Audio, Sequence, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";

type Scene = { label: string; caption: string; illustration: "choose" | "practice" | "help" | "praise" };
type Cue = { text: string; startFrame: number; durationFrames: number };
export type IllustratedPilotProps = { title: string; audio: string; scenes: Scene[]; sceneDurationFrames: number; cues: Cue[] };

const C = { ink:"#183D35", cream:"#FFF9EF", green:"#DDECE2", orange:"#D98252", blue:"#A8C8D8", skin:"#C98F6C", dark:"#36564B", yellow:"#F2C27C", lilac:"#B8A9D8" };

const Person: React.FC<{x:number;y:number;scale?:number;shirt:string;arm?: "down"|"reach"|"up"|"side";frame:number;hair?:string}> = ({x,y,scale=1,shirt,arm="down",frame,hair="#36564B"}) => {
 const bob=Math.sin(frame/18+x/70)*3;
 const left=arm==="reach"?"M-34 -34 Q-75 -80 -82 -112":arm==="up"?"M-34 -34 Q-80 -82 -65 -125":arm==="side"?"M-34 -34 Q-72 0 -86 25":"M-34 -34 Q-55 0 -42 30";
 const right=arm==="up"?"M34 -34 Q80 -82 65 -125":arm==="reach"?"M34 -34 Q70 -60 80 -86":arm==="side"?"M34 -34 Q72 0 86 25":"M34 -34 Q55 0 42 30";
 return <g transform={`translate(${x} ${y+bob}) scale(${scale})`}>
  <path d="M-27 45 L-29 112 M27 45 L29 112" stroke="#36564B" strokeWidth="23" strokeLinecap="round"/>
  <rect x="-44" y="-55" width="88" height="112" rx="29" fill={shirt}/>
  <path d={left} stroke={C.skin} strokeWidth="17" fill="none" strokeLinecap="round"/>
  <path d={right} stroke={C.skin} strokeWidth="17" fill="none" strokeLinecap="round"/>
  <circle cx="0" cy="-94" r="34" fill={C.skin}/>
  <path d={`M-35 -101 Q-34 -140 1 -137 Q34 -134 36 -98 Q14 -119 -8 -116 Q-23 -112 -35 -101`} fill={hair}/>
  <circle cx="-12" cy="-94" r="3.5" fill={C.ink}/><circle cx="12" cy="-94" r="3.5" fill={C.ink}/>
  <path d="M-9 -77 Q0 -68 9 -77" stroke="#7D4A3A" strokeWidth="3" fill="none" strokeLinecap="round"/>
 </g>;
};

const Shirt: React.FC<{x:number;y:number;scale?:number;color:string;frame:number;tilt?:number}> = ({x,y,scale=1,color,frame,tilt=0}) => <g transform={`translate(${x} ${y+Math.sin(frame/15+x)*3}) rotate(${tilt}) scale(${scale})`}>
 <path d="M-30 -42 L-58 -24 L-78 2 L-55 18 L-39 2 L-38 62 L38 62 L39 2 L55 18 L78 2 L58 -24 L30 -42 Q0 -22 -30 -42Z" fill={color} stroke="#8C715D" strokeWidth="5" strokeLinejoin="round"/>
 <path d="M-14 -34 Q0 -15 14 -34" fill="none" stroke="#FFF8EA" strokeWidth="5"/>
 <circle cx="0" cy="-18" r="4" fill="#FFF8EA"/>
 </g>;

const Illustration: React.FC<{kind:Scene["illustration"];frame:number}> = ({kind,frame}) => {
 const pulse=1+Math.sin(frame/12)*.035;
 return <svg viewBox="0 0 900 620" width="100%" height="100%" role="img" aria-label="Adegan belajar mandiri anak bersama orang tua">
 <defs><linearGradient id="room" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#FFF0DB"/><stop offset="1" stopColor="#DCECE3"/></linearGradient></defs>
 <rect x="20" y="20" width="860" height="580" rx="52" fill="url(#room)"/>
 <circle cx="750" cy="112" r="48" fill={C.yellow} opacity=".85"/>
 <path d="M55 510 Q450 475 845 510 L845 565 L55 565Z" fill="#C4D9C9"/>
 <path d="M95 105 L95 440 M95 105 L315 105 L315 440 M95 225 L315 225" stroke="#A98769" strokeWidth="13" fill="#FFFDF8" opacity=".92"/>
 {kind==="choose" && <g>
  <path d="M125 130 L285 130 L285 410 L125 410Z" fill="#F4E6D2"/>
  <path d="M150 170 L260 170" stroke="#A98769" strokeWidth="9" strokeLinecap="round"/>
  <path d="M180 170 L180 205 M230 170 L230 205" stroke="#A98769" strokeWidth="6"/>
  <Shirt x={180} y={265} scale={.72} color={C.blue} frame={frame}/>
  <Shirt x={235} y={265} scale={.72} color={C.orange} frame={frame}/>
  <Person x={470} y={435} scale={.92} shirt={C.blue} arm="reach" frame={frame}/>
  <Person x={690} y={435} scale={.82} shirt={C.orange} arm="side" frame={frame}/>
  <path d={`M405 235 Q440 195 475 235`} stroke={C.orange} strokeWidth="8" fill="none" strokeLinecap="round"/>
  <circle cx="440" cy="190" r="10" fill={C.yellow}/>
 </g>}
 {kind==="practice" && <g>
  <rect x="160" y="370" width="580" height="24" rx="12" fill="#C69C73"/>
  <path d="M205 394 L205 475 M695 394 L695 475" stroke="#A98769" strokeWidth="16"/>
  <Person x={445} y={435} scale={1.05} shirt={C.blue} arm="reach" frame={frame}/>
  <Shirt x={590} y={345} scale={.95} color={C.orange} frame={frame} tilt={Math.sin(frame/10)*5}/>
  <path d="M540 270 Q575 225 610 270" stroke={C.orange} strokeWidth="9" fill="none" strokeLinecap="round"/>
  <circle cx="590" cy="220" r="24" fill="#FFFDF7" stroke={C.orange} strokeWidth="7"/>
  <path d="M580 220 L600 220 M590 210 L590 230" stroke={C.orange} strokeWidth="5" strokeLinecap="round"/>
 </g>}
 {kind==="help" && <g>
  <Person x={385} y={435} scale={1.02} shirt={C.blue} arm="reach" frame={frame}/>
  <Person x={600} y={435} scale={.9} shirt={C.orange} arm="reach" frame={frame}/>
  <Shirt x={485} y={250} scale={.72} color={C.lilac} frame={frame}/>
  <path d="M485 300 Q520 320 545 300" stroke={C.dark} strokeWidth="7" fill="none" strokeLinecap="round"/>
  <circle cx="485" cy="190" r="34" fill="#FFFDF7" stroke={C.orange} strokeWidth="7"/>
  <path d="M485 171 L485 209 M466 190 L504 190" stroke={C.orange} strokeWidth="7" strokeLinecap="round"/>
  <path d="M545 190 Q575 150 605 190" stroke={C.yellow} strokeWidth="8" fill="none" strokeLinecap="round"/>
 </g>}
 {kind==="praise" && <g>
  <Person x={365} y={435} scale={1.02} shirt={C.blue} arm="up" frame={frame}/>
  <Person x={560} y={435} scale={.92} shirt={C.orange} arm="up" frame={frame}/>
  <path d={`M432 220 L450 ${185+Math.sin(frame/8)*7} L468 220 L450 255Z`} fill={C.yellow}/>
  <path d={`M505 175 L518 ${145+Math.sin(frame/9)*6} L531 175 L518 202Z`} fill={C.orange}/>
  <path d={`M350 180 L363 ${150+Math.sin(frame/10)*6} L376 180 L363 205Z`} fill={C.lilac}/>
  <path d="M440 285 Q465 315 490 285" stroke={C.orange} strokeWidth="9" fill="none" strokeLinecap="round"/>
  <circle cx="450" cy="120" r={28*pulse} fill="#FFFDF7" stroke={C.orange} strokeWidth="7"/>
  <path d="M438 120 L447 130 L464 109" stroke={C.orange} strokeWidth="7" fill="none" strokeLinecap="round" strokeLinejoin="round"/>
 </g>}
 </svg>;
};

const PilotScene: React.FC<{scene:Scene;index:number;duration:number}> = ({scene,index,duration}) => {
 const frame=useCurrentFrame(); const {fps}=useVideoConfig();
 const enter=spring({frame,fps,config:{damping:18,stiffness:75}});
 const opacity=interpolate(frame,[0,12,duration-12,duration],[0,1,1,0],{extrapolateLeft:"clamp",extrapolateRight:"clamp"});
 return <AbsoluteFill style={{background:C.cream,justifyContent:"center",alignItems:"center",padding:"100px 72px",opacity}}>
  <div style={{position:"absolute",top:88,left:80,right:80,display:"flex",justifyContent:"space-between",alignItems:"center"}}>
   <div style={{fontSize:25,fontWeight:900,letterSpacing:5,color:C.dark}}>ALBIRUNI STUDIO</div>
   <div style={{fontSize:22,fontWeight:800,color:C.orange}}>LANGKAH {String(index+1).padStart(2,"0")}</div>
  </div>
  <div style={{width:"100%",height:650,transform:`translateY(${interpolate(enter,[0,1],[45,0])}px) scale(${interpolate(enter,[0,1],[.96,1])})`}}>
   <Illustration kind={scene.illustration} frame={frame}/>
  </div>
  <div style={{width:"100%",marginTop:36,background:"#FFFFFF",borderRadius:34,padding:"38px 42px",boxShadow:"0 18px 48px rgba(24,61,53,.12)"}}>
   <div style={{fontSize:44,lineHeight:1.08,fontWeight:900,color:C.ink}}>{scene.label}</div>
   <div style={{fontSize:29,lineHeight:1.3,color:C.dark,marginTop:18}}>{scene.caption}</div>
  </div>
  <div style={{position:"absolute",bottom:70,left:80,right:80,height:9,background:"#D7E3D9",borderRadius:20,overflow:"hidden"}}>
   <div style={{height:"100%",width:`${((index+1)/4)*100}%`,background:C.orange,borderRadius:20}}/>
  </div>
 </AbsoluteFill>;
};

export const ParentingIllustratedShort: React.FC<IllustratedPilotProps> = ({title,audio,scenes,sceneDurationFrames,cues}) => {
 const duration=Math.max(1,scenes.length*sceneDurationFrames);
 return <AbsoluteFill style={{background:C.cream,fontFamily:"Arial, sans-serif"}}>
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
