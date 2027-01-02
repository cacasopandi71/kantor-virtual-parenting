import React from "react";
import { getCharacterMotionFrame } from "./motion_profiles.mjs";
import { getGripHandProfile } from "./hand_profiles.mjs";
import type { CharacterPose, CharacterRole, InteractionKind, StoryCharacter } from "./types";
type CharacterInteractionMotion = { handLocalX?:number; handLocalY?:number; handSide?:number; handRotation?:number; grip?:number; response?:boolean; responseIntensity?:number; contact?:boolean; perspectiveScale?:number; bodyLean?:number };
const SKIN="#C98F6C";
const HAIR:Record<CharacterRole,string>={child:"#5A4037",parent:"#344A40",teacher:"#493B5C"};
const armPath:Record<CharacterPose,string>={neutral:"M-31 -25 Q-54 10 -42 38",reach:"M-31 -25 Q-70 -58 -86 -82",observe:"M-31 -25 Q-60 8 -76 22",help:"M-31 -25 Q-70 -48 -83 -66",celebrate:"M-31 -25 Q-72 -76 -64 -105",sit:"M-31 -25 Q-58 4 -48 35"};
export type CharacterEmotionVisual={expression:string;bodyLanguage:string;motion?:string};
const phaseFromId=(id:string)=>Array.from(id).reduce((sum,char)=>(sum+char.charCodeAt(0))%113,0);
const Character:React.FC<{character:StoryCharacter;frame:number;visual?:CharacterEmotionVisual;interaction?:InteractionKind;interactionMotion?:CharacterInteractionMotion}>=({character,frame,visual,interaction,interactionMotion})=>{
 const body=visual?.bodyLanguage??"balanced";
 const expression=visual?.expression??"neutral";
 const motion=visual?.motion??"gentle-breathe";
 const motionFrame=getCharacterMotionFrame(motion,frame,phaseFromId(character.id));
 const response=interactionMotion?.responseIntensity??(interactionMotion?.response?1:0);
 const responseWave=Math.sin(Math.PI*Math.min(1,Math.max(0,response)));
 const bob=motionFrame.bob+(body==="upright-open"?-1:0)+responseWave*1.25;
 const leftArm=body==="relaxed-open"?"M-31 -25 Q-65 -8 -72 18":body==="rigid-posture"?"M-31 -25 Q-43 2 -39 32":body==="lean-forward"?"M-31 -25 Q-62 -42 -70 -58":armPath[character.pose];
 const rightArm=character.pose==="celebrate"?"M31 -25 Q72 -76 64 -105":body==="relaxed-open"?"M31 -25 Q65 -8 72 18":body==="rigid-posture"?"M31 -25 Q43 2 39 32":body==="lean-forward"?"M31 -25 Q62 -42 70 -58":character.pose==="reach"||character.pose==="help"?"M31 -25 Q68 -52 82 -72":body==="guarded-posture"?"M31 -25 Q48 -4 38 24":"M31 -25 Q54 8 42 38";
 const interactionArms:Partial<Record<InteractionKind,string>>={reach:"M31 -25 Q68 -52 82 -72",hold:"M31 -25 Q72 -10 92 -4",point:"M31 -25 Q82 -55 105 -70",assist:"M31 -25 Q70 -32 88 -25",place:"M31 -25 Q72 0 85 18"};
 const side=interactionMotion?.handSide??1;
 const handX=interactionMotion?.handLocalX??side*82;
 const handY=interactionMotion?.handLocalY??-72;
 const elbowX=side*Math.min(76,Math.abs(handX)*0.58);
 const elbowY=Math.min(38,Math.max(-72,handY*0.58-8));
 const activePath=interactionMotion?`M${side*31} -25 Q${elbowX} ${elbowY} ${handX} ${handY}`:interaction?interactionArms[interaction]??rightArm:rightArm;
 const roleScale=character.role==="child"?0.86:1;
 const shoulderY=body==="slumped-posture"?5:body==="tense-shoulders"?-3:body==="upright-open"?-5:body==="rigid-posture"?-2:0;
 const eyeY=expression==="drooping-eyes"?-84:-88;
 const eyeRadius=expression==="wide-alert-eyes"?4.5:3.5;
 const emotionalSmile=expression==="bright-smile"||character.pose==="celebrate";
 const mouth=emotionalSmile||response>0.45?`M-12 -72 Q0 ${-72+15*Math.max(emotionalSmile?1:0,response)} 12 -72`:expression==="soft-smile"?"M-9 -72 Q0 -65 9 -72":expression==="tight-mouth"||expression==="pressed-lips"?"M-9 -71 L9 -71":expression==="soft-frown"?"M-9 -68 Q0 -76 9 -68":"M-8 -72 Q0 -66 8 -72";
 const brows=expression==="furrowed-brows"?"M-20 -100 L-7 -95 M7 -95 L20 -100":expression==="focused-eyes"?"M-20 -96 L-7 -98 M7 -98 L20 -96":"M-19 -98 L-7 -98 M7 -98 L19 -98";
 const lean=interactionMotion?`rotate(${(interactionMotion.bodyLean??0)*18+responseWave*3.2-2} 0 0)`:body==="lean-forward"?"rotate(-3 0 0)":body==="rigid-posture"?"rotate(1 0 0)":"";
 const handRotation=interactionMotion?.handRotation??0;
 return <g transform={`translate(0 ${bob}) scale(${character.scale*roleScale}) ${lean}`}>
  <g transform={`translate(0 ${-48*(motionFrame.breathScale-1)}) scale(1 ${motionFrame.breathScale})`}>
   <path d="M-24 44 L-28 120 M24 44 L28 120" stroke="#36564B" strokeWidth="22" strokeLinecap="round"/>
   <rect x="-42" y={-48+shoulderY} width="84" height="104" rx="28" fill={character.color}/>
   <g transform={`translate(0 ${motionFrame.armOffset})`}>
    <path d={interactionMotion&&side<0?activePath:leftArm} stroke={SKIN} strokeWidth="16" fill="none" strokeLinecap="round"/>
    <path d={interactionMotion&&side>0?activePath:interactionMotion?rightArm:interaction?interactionArms[interaction]??rightArm:rightArm} stroke={SKIN} strokeWidth="16" fill="none" strokeLinecap="round"/>
    {interactionMotion&&(()=>{const grip=getGripHandProfile(interactionMotion.grip??0,handRotation);const curl=grip.curl;return <g transform={`translate(${handX} ${handY}) rotate(${grip.rotation}) scale(${(interactionMotion.perspectiveScale??1)*grip.palmScale})`}>
      <ellipse cx="0" cy="0" rx={grip.palmWidth/2} ry={grip.palmHeight/2} fill={SKIN} stroke="#8D5E4A" strokeWidth="1.15"/>
      {[-1.5,-0.5,0.5,1.5].map((slot)=>{const spread=grip.fingerSpread*slot;const baseX=slot*1.85+spread;const tipX=baseX*(1-grip.curl*0.34);const tipY=-grip.fingerLength*(0.72+grip.curl*0.28)+Math.abs(slot)*0.48;return <g key={slot}><path d={`M${baseX} -1.1 Q${baseX+slot*0.38} ${tipY*0.45} ${tipX} ${tipY}`} fill="none" stroke="#8D5E4A" strokeWidth={grip.fingerWidth} strokeLinecap="round"/><path d={`M${tipX-0.45} ${tipY+0.25} q0.45 -0.45 0.9 0`} fill="none" stroke="#F0C1A2" strokeWidth="0.48" strokeLinecap="round"/></g>;})}
      <path d={`M${-grip.palmWidth*0.43} 0.1 Q${-grip.palmWidth*0.92} ${1.8+grip.thumbOpposition*2.4} ${-grip.pinchGap*0.55} ${4.2+grip.thumbOpposition*0.7} Q-0.7 5.2 0.7 2.7`} fill="none" stroke="#8D5E4A" strokeWidth="2.6" strokeLinecap="round"/>
      {grip.contact&&<path d={`M-4.4 2.8 Q-2.3 4.8 0 3.3 M1.3 3.5 Q3.1 4.7 4.6 2.5`} fill="none" stroke="#F3C4A4" strokeWidth="1.25" strokeLinecap="round"/>}
    </g>;})()}
   </g>
  </g>
  <g transform={`rotate(${motionFrame.headTilt-responseWave*2} 0 -88)`}>
   <circle cx="0" cy="-88" r="34" fill={SKIN}/>
   <path d="M-34 -96 Q-34 -132 0 -130 Q34 -128 35 -94 Q12 -114 -8 -111 Q-23 -108 -34 -96" fill={HAIR[character.role]}/>
   <path d={brows} stroke="#49352E" strokeWidth="3" strokeLinecap="round" fill="none"/>
   <ellipse cx="-12" cy={eyeY} rx={eyeRadius+responseWave*0.35} ry={(eyeRadius+responseWave*0.35)*motionFrame.blinkScale} fill="#183D35"/>
   <ellipse cx="12" cy={eyeY} rx={eyeRadius+responseWave*0.35} ry={(eyeRadius+responseWave*0.35)*motionFrame.blinkScale} fill="#183D35"/>
   <path d={mouth} stroke="#7D4A3A" strokeWidth="3" fill="none" strokeLinecap="round"/>
  </g>
 </g>;
};
export const CharacterRegistry:Record<CharacterRole,React.FC<{character:StoryCharacter;frame:number;visual?:CharacterEmotionVisual;interaction?:InteractionKind;interactionMotion?:CharacterInteractionMotion}>>={child:Character,parent:Character,teacher:Character};
export const CharacterActor:React.FC<{character:StoryCharacter;frame:number;visual?:CharacterEmotionVisual;interaction?:InteractionKind;interactionMotion?:CharacterInteractionMotion}> = ({character,frame,visual,interaction,interactionMotion}) => { const Component=CharacterRegistry[character.role]; return <Component character={character} frame={frame} visual={visual} interaction={interaction} interactionMotion={interactionMotion}/>; };
