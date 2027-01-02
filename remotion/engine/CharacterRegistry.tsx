import React from "react";
import type { CharacterPose, CharacterRole, StoryCharacter } from "./types";
const SKIN="#C98F6C";
const HAIR:Record<CharacterRole,string>={child:"#5A4037",parent:"#344A40",teacher:"#493B5C"};
const armPath:Record<CharacterPose,string>={neutral:"M-31 -25 Q-54 10 -42 38",reach:"M-31 -25 Q-70 -58 -86 -82",observe:"M-31 -25 Q-60 8 -76 22",help:"M-31 -25 Q-70 -48 -83 -66",celebrate:"M-31 -25 Q-72 -76 -64 -105",sit:"M-31 -25 Q-58 4 -48 35"};
export type CharacterEmotionVisual={expression:string;bodyLanguage:string;motion?:string};
const Character:React.FC<{character:StoryCharacter;frame:number;visual?:CharacterEmotionVisual}>=({character,frame,visual})=>{
 const body=visual?.bodyLanguage??"balanced";
 const expression=visual?.expression??"neutral";
 const bob=Math.sin(frame/18+character.x)*2.2+(body==="upright-open"?-1.5:0);
 const rightArm=character.pose==="celebrate"?"M31 -25 Q72 -76 64 -105":character.pose==="reach"||character.pose==="help"?"M31 -25 Q68 -52 82 -72":body==="guarded-posture"?"M31 -25 Q48 -4 38 24":"M31 -25 Q54 8 42 38";
 const roleScale=character.role==="child"?0.86:1;
 const shoulderY=body==="slumped-posture"?5:body==="tense-shoulders"?-3:body==="upright-open"?-5:0;
 const eyeY=expression==="drooping-eyes"?-84:-88;
 const eyeRadius=expression==="wide-alert-eyes"?4.5:3.5;
 const mouth=expression==="bright-smile"||character.pose==="celebrate"?"M-12 -72 Q0 -56 12 -72":expression==="soft-smile"?"M-9 -72 Q0 -65 9 -72":expression==="tight-mouth"||expression==="pressed-lips"?"M-9 -71 L9 -71":expression==="soft-frown"?"M-9 -68 Q0 -76 9 -68":"M-8 -72 Q0 -66 8 -72";
 const brows=expression==="furrowed-brows"?"M-20 -100 L-7 -95 M7 -95 L20 -100":expression==="focused-eyes"?"M-20 -96 L-7 -98 M7 -98 L20 -96":"M-19 -98 L-7 -98 M7 -98 L19 -98";
 return <g transform={`translate(0 ${bob}) scale(${character.scale*roleScale})`}>
  <path d="M-24 44 L-28 120 M24 44 L28 120" stroke="#36564B" strokeWidth="22" strokeLinecap="round"/>
  <rect x="-42" y={-48+shoulderY} width="84" height="104" rx="28" fill={character.color}/>
  <path d={armPath[character.pose]} stroke={SKIN} strokeWidth="16" fill="none" strokeLinecap="round"/>
  <path d={rightArm} stroke={SKIN} strokeWidth="16" fill="none" strokeLinecap="round"/>
  <circle cx="0" cy="-88" r="34" fill={SKIN}/>
  <path d="M-34 -96 Q-34 -132 0 -130 Q34 -128 35 -94 Q12 -114 -8 -111 Q-23 -108 -34 -96" fill={HAIR[character.role]}/>
  <path d={brows} stroke="#49352E" strokeWidth="3" strokeLinecap="round" fill="none"/>
  <circle cx="-12" cy={eyeY} r={eyeRadius} fill="#183D35"/><circle cx="12" cy={eyeY} r={eyeRadius} fill="#183D35"/>
  <path d={mouth} stroke="#7D4A3A" strokeWidth="3" fill="none" strokeLinecap="round"/>
 </g>;
};
export const CharacterRegistry:Record<CharacterRole,React.FC<{character:StoryCharacter;frame:number;visual?:CharacterEmotionVisual}>>={child:Character,parent:Character,teacher:Character};
export const CharacterActor:React.FC<{character:StoryCharacter;frame:number;visual?:CharacterEmotionVisual}> = ({character,frame,visual}) => { const Component=CharacterRegistry[character.role]; return <Component character={character} frame={frame} visual={visual}/>; };
