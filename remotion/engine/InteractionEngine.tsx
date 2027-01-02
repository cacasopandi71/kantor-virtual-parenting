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
    <ellipse cx="0" cy="0" rx="1.05" ry="0.72" fill="#C98F6C" stroke="#754C3B" strokeWidth="0.22"/>
    <path d="M-0.78 -0.1 Q-1.32 -0.78 -0.82 -1.05 M-0.25 -0.48 Q-0.7 -1.35 -0.18 -1.55 M0.28 -0.48 Q0.12 -1.35 0.62 -1.42 M0.72 -0.12 Q1.35 -0.78 1.28 -1.02" fill="none" stroke="#754C3B" strokeWidth="0.28" strokeLinecap="round"/>
    <path d="M-0.78 0.12 Q-1.5 0.52 -0.78 0.92 Q-0.25 1.05 0.12 0.55" fill="none" stroke="#754C3B" strokeWidth="0.34" strokeLinecap="round"/>
    <path d="M-0.75 0.52 Q0 0.92 0.75 0.48" fill="none" stroke="#F3C4A4" strokeWidth="0.2" strokeLinecap="round"/>
  </g>}
 </svg>;
};