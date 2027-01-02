import React from "react";
import type { ActionKind } from "./types";
export const ParentingVisual:React.FC<{kind:ActionKind;frame:number;accent:string}>=({kind,frame,accent})=>{
 const pulse=1+Math.sin(frame/12)*0.035;
 const shirt=(x:number,y:number,color:string,delay=0)=><g transform={`translate(${x} ${y+Math.sin((frame+delay)/15)*3}) scale(${pulse})`}><path d="M-28 -36 L-54 -20 L-70 3 L-50 18 L-36 3 L-35 52 L35 52 L36 3 L50 18 L70 3 L54 -20 L28 -36 Q0 -18 -28 -36Z" fill={color} stroke="#8C715D" strokeWidth="4" strokeLinejoin="round"/><path d="M-12 -29 Q0 -12 12 -29" stroke="#FFF8EA" strokeWidth="4" fill="none"/></g>;
 return <svg viewBox="0 0 900 500" width="100%" height="100%" role="img" aria-label={`Ilustrasi aktivitas parenting: ${kind}`}>
  <rect x="18" y="18" width="864" height="464" rx="42" fill="#FFF8ED"/><path d="M48 400 Q450 370 852 400 L852 458 L48 458Z" fill="#DDECE2"/>
  {kind==="choose-clothes"&&<>{shirt(330,250,"#A8C8D8")}{shirt(465,250,"#D98252",4)}<path d="M260 330 H540" stroke="#B48A67" strokeWidth="12" strokeLinecap="round"/></>}
  {kind==="practice-dressing"&&<>{shirt(450,265,"#D98252")}<circle cx="450" cy="150" r="42" fill="#F2C27C"/><path d="M430 150 H470 M450 130 V170" stroke={accent} strokeWidth="8" strokeLinecap="round"/></>}
  {kind==="observe-child"&&<><rect x="270" y="325" width="360" height="16" rx="8" fill="#B48A67"/><rect x="300" y="341" width="18" height="90" fill="#B48A67"/><rect x="582" y="341" width="18" height="90" fill="#B48A67"/><circle cx="450" cy="260" r="52" fill="#A8C8D8"/><path d="M425 260 Q450 280 475 260" stroke="#36564B" strokeWidth="8" fill="none" strokeLinecap="round"/><path d="M630 160 Q670 120 710 160" stroke={accent} strokeWidth="8" fill="none" strokeLinecap="round"/></>}
  {kind==="offer-help"&&<><path d="M310 280 Q450 170 590 280" stroke={accent} strokeWidth="12" fill="none" strokeLinecap="round"/><circle cx="450" cy="230" r="42" fill="#F2C27C"/><path d="M430 230 H470 M450 210 V250" stroke="#36564B" strokeWidth="8" strokeLinecap="round"/></>}
  {kind==="celebrate"&&<>{[330,450,570].map((x,i)=><path key={i} d={`M${x} 150 l12 30 30 12 -30 12 -12 30 -12 -30 -30 -12 30 -12Z`} fill={i===1?accent:"#F2C27C"}/ >)}<path d="M350 330 Q450 370 550 330" stroke="#36564B" strokeWidth="12" fill="none" strokeLinecap="round"/></>}
  {kind==="talk"&&<><rect x="300" y="200" width="300" height="145" rx="28" fill="#DDECE2"/><path d="M360 270 H540 M360 305 H500" stroke="#36564B" strokeWidth="12" strokeLinecap="round"/></>}
 </svg>;
};