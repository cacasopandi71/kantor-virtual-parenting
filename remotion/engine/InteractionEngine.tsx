import React from "react";
import {getInteractionFrame,resolveInteractionTarget} from "./interaction_profiles.mjs";
import {getChoreographyProgress} from "./semantic_choreography.mjs";
import type {StoryCharacter,StoryInteraction,StoryProp} from "./types";
export type InteractionMotion=ReturnType<typeof getInteractionFrame>;
export const InteractionOverlay:React.FC<{interaction:StoryInteraction;characters:StoryCharacter[];props:StoryProp[];frame:number;interactionIndex?:number;interactionCount?:number;durationFrames?:number}>=({interaction,characters,props,frame,interactionIndex=0,interactionCount=1,durationFrames=150})=>{
 const points=resolveInteractionTarget(interaction,characters,props);
 const progress=getChoreographyProgress(frame,interactionIndex,interactionCount,durationFrames,interaction.progress??1);
 const motion=getInteractionFrame(interaction.kind,frame,progress,points?.actor,points?.target,points?.receiver);
 if(!points||!motion||progress<=0)return null;
 return <svg viewBox="0 0 100 100" preserveAspectRatio="none" style={{position:"absolute",inset:0,width:"100%",height:"100%",overflow:"visible",pointerEvents:"none",zIndex:5}}>
  {motion.contact&&<circle cx={motion.handX} cy={motion.handY} r={0.9+motion.pulse*0.45} fill="#D98252" opacity={0.18+motion.pulse*0.16}/>}
  {motion.attached&&<circle cx={motion.propX} cy={motion.propY} r={0.42} fill="#FFF8EA" opacity={0.7}/>}
  {(motion.grip??0)>=0.18&&<g transform={`translate(${motion.handX} ${motion.handY}) rotate(${motion.handRotation??0}) scale(${motion.perspectiveScale??1})`}>
    <ellipse cx="0" cy="0" rx="1.42" ry="0.96" fill="#C98F6C" stroke="#754C3B" strokeWidth="0.24"/>
    <path d="M-1.05 -0.12 Q-1.8 -0.92 -1.18 -1.58 M-0.38 -0.58 Q-0.92 -1.68 -0.22 -2.12 M0.34 -0.58 Q0.18 -1.72 0.82 -2.04 M1.02 -0.1 Q1.82 -0.9 1.72 -1.5" fill="none" stroke="#754C3B" strokeWidth="0.38" strokeLinecap="round"/>
    <path d="M-1.02 0.12 Q-1.9 0.72 -1.05 1.24 Q-0.34 1.42 0.22 0.72" fill="none" stroke="#754C3B" strokeWidth="0.42" strokeLinecap="round"/>
    <path d="M-1.02 0.62 Q0 1.22 1.02 0.58" fill="none" stroke="#F3C4A4" strokeWidth="0.25" strokeLinecap="round"/>
    {motion.contact&&<g opacity={0.78}><path d="M-2.25 1.1 Q-1.65 1.65 -1.05 1.18 M1.05 1.18 Q1.65 1.65 2.25 1.1" fill="none" stroke="#F8E4C8" strokeWidth="0.32" strokeLinecap="round"/><path d="M-2.7 -0.15 Q-2.2 -0.5 -1.85 -0.2 M1.85 -0.2 Q2.2 -0.5 2.7 -0.15" fill="none" stroke="#754C3B" strokeWidth="0.2" strokeLinecap="round"/></g>}
  </g>}
 </svg>;
};