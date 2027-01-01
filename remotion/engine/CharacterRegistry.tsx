import React from "react";
import type { CharacterPose, CharacterRole, StoryCharacter } from "./types";
const SKIN="#C98F6C";
const HAIR:Record<CharacterRole,string>={child:"#5A4037",parent:"#344A40",teacher:"#493B5C"};
const armPath:Record<CharacterPose,string>={neutral:"M-31 -25 Q-54 10 -42 38",reach:"M-31 -25 Q-70 -58 -86 -82",observe:"M-31 -25 Q-60 8 -76 22",help:"M-31 -25 Q-70 -48 -83 -66",celebrate:"M-31 -25 Q-72 -76 -64 -105",sit:"M-31 -25 Q-58 4 -48 35"};
const Character:React.FC<{character:StoryCharacter;frame:number}>=({character,frame})=>{
 const bob=Math.sin(frame/18+character.x)*2.2;
 const rightArm=character.pose==="celebrate"?"M31 -25 Q72 -76 64 -105":character.pose==="reach"||character.pose==="help"?"M31 -25 Q68 -52 82 -72":"M31 -25 Q54 8 42 38";
 const roleScale=character.role==="child"?0.86:1;
 return <g transform={`translate(0 ${bob}) scale(${character.scale*roleScale})`}>
  <path d="M-24 44 L-28 120 M24 44 L28 120" stroke="#36564B" strokeWidth="22" strokeLinecap="round"/>
  <rect x="-42" y="-48" width="84" height="104" rx="28" fill={character.color}/>
  <path d={armPath[character.pose]} stroke={SKIN} strokeWidth="16" fill="none" strokeLinecap="round"/>
  <path d={rightArm} stroke={SKIN} strokeWidth="16" fill="none" strokeLinecap="round"/>
  <circle cx="0" cy="-88" r="34" fill={SKIN}/>
  <path d="M-34 -96 Q-34 -132 0 -130 Q34 -128 35 -94 Q12 -114 -8 -111 Q-23 -108 -34 -96" fill={HAIR[character.role]}/>
  <circle cx="-12" cy="-88" r="3.5" fill="#183D35"/><circle cx="12" cy="-88" r="3.5" fill="#183D35"/>
  <path d={character.pose==="celebrate"?"M-11 -72 Q0 -58 11 -72":"M-8 -72 Q0 -66 8 -72"} stroke="#7D4A3A" strokeWidth="3" fill="none" strokeLinecap="round"/>
 </g>;
};
export const CharacterRegistry:Record<CharacterRole,React.FC<{character:StoryCharacter;frame:number}>>={child:Character,parent:Character,teacher:Character};
export const CharacterActor:React.FC<{character:StoryCharacter;frame:number}> = ({character,frame}) => { const Component=CharacterRegistry[character.role]; return <Component character={character} frame={frame}/>; };