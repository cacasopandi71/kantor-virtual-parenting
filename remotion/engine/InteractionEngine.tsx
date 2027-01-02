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
 return <svg viewBox="0 0 100 100" preserveAspectRatio="none" style={{position:"absolute",inset:0,width:"100%",height:"100%",overflow:"visible",pointerEvents:"none",zIndex:2}}>
  {motion.contact&&<circle cx={motion.handX} cy={motion.handY} r={0.9+motion.pulse*0.45} fill="#D98252" opacity={0.35+motion.pulse*0.3}/>} 
  {motion.attached&&<circle cx={motion.propX} cy={motion.propY} r={0.55} fill="#FFF8EA" opacity={0.8}/>} 
 </svg>;
};