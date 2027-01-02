import React from "react";
import type { StoryProp } from "./types";
const Shape:React.FC<{prop:StoryProp;frame:number}>=({prop,frame})=>{
 const pulse=1+Math.sin((frame+prop.id.length*7)/18)*0.018;
 return <g transform={`translate(0 ${Math.sin((frame+prop.id.length)/20)*1.5}) scale(${pulse})`} stroke="#765D4C" strokeWidth="3" strokeLinejoin="round" strokeLinecap="round">
 {prop.kind==="shirt"&&<><path d="M-20 -28 L-38 -16 L-50 5 L-35 16 L-25 4 L-25 35 L25 35 L25 4 L35 16 L50 5 L38 -16 L20 -28 Q0 -14 -20 -28Z" fill={prop.color}/><path d="M-9 -24 Q0 -11 9 -24" fill="none" stroke="#FFF8EA"/></>}
 {prop.kind==="pants"&&<path d="M-28 -34 H28 L22 38 L4 38 L0 4 L-4 38 L-22 38Z" fill={prop.color}/>}
 {prop.kind==="hanger"&&<><path d="M0 -30 Q18 -40 10 -24 Q0 -14 -4 -7" fill="none"/><path d="M-45 5 L0 -8 L45 5 L34 20 H-34Z" fill="#E8C98E"/></>}
 {prop.kind==="clothing-rack"&&<><path d="M-44 -30 H44 M-34 -30 V36 M34 -30 V36 M-48 36 H48" fill="none" strokeWidth="6"/><path d="M-25 -25 L-17 -12 L-9 -25 M5 -25 L13 -12 L21 -25" fill="none" stroke={prop.color}/></>}
 {prop.kind==="basket"&&<><path d="M-38 -5 H38 L30 34 H-30Z" fill={prop.color}/><path d="M-25 -5 Q0 -48 25 -5" fill="none" strokeWidth="5"/></>}
 {prop.kind==="book"&&<><path d="M-38 -28 Q-12 -36 0 -20 Q12 -36 38 -28 V30 Q12 20 0 36 Q-12 20 -38 30Z" fill={prop.color}/><path d="M0 -20 V36" fill="none"/></>}
 {prop.kind==="toy"&&<><circle cx="0" cy="0" r="32" fill={prop.color}/><circle cx="-11" cy="-7" r="3" fill="#183D35"/><circle cx="11" cy="-7" r="3" fill="#183D35"/><path d="M-12 10 Q0 22 12 10" fill="none"/></>}
 </g>;
};
export const SemanticProp:React.FC<{prop:StoryProp;frame:number}>=({prop,frame})=><svg viewBox="-60 -48 120 96" width="100%" height="100%" aria-label={prop.kind}><Shape prop={prop} frame={frame}/></svg>;
