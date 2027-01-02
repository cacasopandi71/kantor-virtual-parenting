import React from "react";
import {getInteractionFrame,resolveInteractionTarget} from "./interaction_profiles.mjs";
import {getChoreographyProgress} from "./semantic_choreography.mjs";
import type {StoryCharacter,StoryInteraction,StoryProp} from "./types";
export const InteractionOverlay:React.FC<{interaction:StoryInteraction;characters:StoryCharacter[];props:StoryProp[];frame:number;interactionIndex?:number;interactionCount?:number;durationFrames?:number}>=({interaction,characters,props,frame,interactionIndex=0,interactionCount=1,durationFrames=150})=>{
 const points=resolveInteractionTarget(interaction,characters,props);
 const progress=getChoreographyProgress(frame,interactionIndex,interactionCount,durationFrames,interaction.progress??1);
 const motion=getInteractionFrame(interaction.kind,frame,progress);
 if(!points||!motion||progress<=0)return null;
 const {actor,target}=points,midX=(actor.x+target.x)/2,midY=(actor.y+target.y)/2-5;
 return <svg viewBox="0 0 100 100" preserveAspectRatio="none" style={{position:"absolute",inset:0,width:"100%",height:"100%",overflow:"visible",pointerEvents:"none",zIndex:2}}>
  <path d={`M ${actor.x} ${actor.y} Q ${midX} ${midY} ${target.x} ${target.y}`} fill="none" stroke="#D98252" strokeWidth="0.55" strokeDasharray="1.6 1.8" strokeDashoffset={motion.dashOffset} opacity={motion.opacity}/>
  <circle cx={target.x} cy={target.y} r={1.25+motion.pulse*0.35} fill="#D98252" opacity={0.42+motion.pulse*0.3}/>
 </svg>;
};
