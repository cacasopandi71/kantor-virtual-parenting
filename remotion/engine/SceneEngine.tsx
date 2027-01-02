import React from "react";
import { AbsoluteFill, Sequence, useCurrentFrame } from "remotion";
import { CharacterActor } from "./CharacterRegistry";
import { getEmotionVisualProfile } from "./emotion_profiles.mjs";
import { getDepthLayerStyle, getVisualFocusStyle, resolveVisualFocusTarget } from "./focus_profiles.mjs";
import { getLayoutMetrics, getCharacterPosition, getSceneLayoutStyle } from "./LayoutEngine";
import { ParentingVisual } from "./ParentingVisuals";
import { SemanticProp } from "./PropRegistry";
import { InteractionOverlay } from "./InteractionEngine";
import { getInteractionFrame, resolveInteractionTarget } from "./interaction_profiles.mjs";
import { useSceneAnimation } from "./AnimationRegistry";
import { getSceneTransitionFrame } from "./transition_profiles.mjs";
import { getSceneCameraFrame } from "./camera_profiles.mjs";
import { getAtmosphereFrame } from "./atmosphere_profiles.mjs";
import type { InteractionKind, Storyboard, StoryScene } from "./types";
import { resolveSceneChoreography, getChoreographyProgress } from "./semantic_choreography.mjs";

const SceneView:React.FC<{scene:StoryScene;format:Storyboard["format"];index:number;previousCaption?:string}>=({scene,format,index,previousCaption})=>{
 const frame=useCurrentFrame(); const metrics=getLayoutMetrics(format); const motion=useSceneAnimation(scene.animation,scene.durationFrames);
 const transition=getSceneTransitionFrame(scene.transition?.type??"cut",frame,scene.transition?.durationFrames??18);
 const camera=getSceneCameraFrame(scene.camera?.type??"static",frame,scene.durationFrames,scene.camera?.intensity??0.6);
 const focusTarget=resolveVisualFocusTarget(scene.focus?.target??"balanced",scene.characters);
 const focusIntensity=scene.focus?.intensity??0.55;
 const choreography=resolveSceneChoreography(scene,{previousCaption}); const sceneProps=choreography.props; const sceneInteractions=choreography.interactions;
 const interactionFrames=sceneInteractions.map((item,interactionIndex)=>{const points=resolveInteractionTarget(item,scene.characters,sceneProps);const progress=getChoreographyProgress(frame,interactionIndex,sceneInteractions.length,scene.durationFrames,item.progress??1);return {item,progress,points,motion:getInteractionFrame(item.kind,frame,progress,points?.actor,points?.target,points?.receiver)};});
 const activeInteraction=interactionFrames.filter(entry=>entry.progress>0.05).at(-1);
 const captionSize=format==="shorts"?43:36;
 const actionFocus=getVisualFocusStyle(focusTarget,"action",focusIntensity);
 const atmosphere=getAtmosphereFrame(scene.atmosphere?.preset??"neutral",frame,scene.atmosphere?.intensity??(scene.atmosphere?0.5:0));
 return <AbsoluteFill style={{opacity:motion.opacity*transition.opacity,transform:transition.transform==="none"?motion.transform:`${transition.transform} ${motion.transform}`}}>
  <div style={getSceneLayoutStyle(scene.layout,metrics)}>
   <div style={{position:"absolute",inset:0,transform:camera.transform,transformOrigin:"50% 50%"}}>
    <div aria-hidden="true" style={{position:"absolute",inset:0,zIndex:0,pointerEvents:"none",opacity:atmosphere.opacity,backgroundImage:atmosphere.backgroundImage}}/>
    <div style={{position:"absolute",inset:0,opacity:0.96*actionFocus.opacity,transform:actionFocus.transform,filter:actionFocus.filter,zIndex:1}}><ParentingVisual kind={scene.action.kind} frame={frame} accent={scene.accent??"#D98252"}/></div>
    {sceneInteractions.map((interaction,interactionIndex)=><InteractionOverlay key={interaction.id} interaction={interaction} characters={scene.characters} props={sceneProps} frame={frame} interactionIndex={interactionIndex} interactionCount={sceneInteractions.length} durationFrames={scene.durationFrames}/> )}
    {sceneProps.map(prop=>{
      const carried=interactionFrames.find(entry=>entry.item.targetType==="prop"&&entry.item.targetId===prop.id&&(entry.motion?.attached||entry.motion?.released));
      const position={left:`${carried?.motion?.propX??prop.x}%`,top:`${carried?.motion?.propY??prop.y}%`,position:"absolute" as const,transform:"translate(-50%,-50%)",width:metrics.width*0.11*prop.scale*(carried?.motion?.perspectiveScale??1),height:metrics.stageHeight*0.18*prop.scale*(carried?.motion?.perspectiveScale??1)};
      const depth=getDepthLayerStyle(prop.depth??"midground");
      return <div key={prop.id} style={{...position,zIndex:depth.zIndex+1,opacity:depth.opacity,filter:depth.filter}}><SemanticProp prop={prop} frame={frame}/></div>;
    })}
    {scene.characters.map(character=>{
      const position=getCharacterPosition(character.x,character.y,metrics);
      const depth=getDepthLayerStyle(character.depth??"midground");
      const focus=getVisualFocusStyle(focusTarget,character.role,focusIntensity);
      const profile=getEmotionVisualProfile(scene.emotion);
      const receiverResponding=activeInteraction?.item.handoffToId===character.id?(activeInteraction.motion?.receiverMotion?.responseIntensity??0):0;
      const visual=receiverResponding>0.8?{...profile,expression:"bright-smile",bodyLanguage:"lean-forward",motion:profile.motion}:receiverResponding>0.2?{...profile,bodyLanguage:"lean-forward",motion:profile.motion}:character.role==="parent"&&["sad","frustrated","anxious"].includes(scene.emotion??"")?{...profile,expression:"soft-smile",bodyLanguage:"relaxed-open"}:character.role==="parent"&&scene.emotion==="proud"?{...profile,expression:"bright-smile",bodyLanguage:"upright-open"}:profile;
      return <div key={character.id} style={{...position,zIndex:depth.zIndex,opacity:depth.opacity,filter:depth.filter}}>
       <div style={{opacity:focus.opacity,transform:focus.transform,filter:focus.filter,transformOrigin:"center center",width:"100%",height:"100%"}}>
        <svg viewBox="-150 -180 300 340" width="100%" height="100%" style={{overflow:"visible"}} role="img" aria-label={`${character.role} ${character.pose}, ${scene.emotion??"neutral"}`}><CharacterActor character={character} frame={frame} visual={visual} interaction={activeInteraction?.item.actorId===character.id?activeInteraction.item.kind as InteractionKind:undefined} interactionMotion={activeInteraction?.item.actorId===character.id?activeInteraction.motion??undefined:activeInteraction?.item.handoffToId===character.id?activeInteraction.motion?.receiverMotion:undefined}/></svg>
       </div>
      </div>;
    })}
   </div>
  </div>
  <div style={{position:"absolute",left:metrics.safeX,right:metrics.safeX,bottom:metrics.captionBottom,textAlign:"center",color:"#183D35"}}>
   <div style={{fontSize:format==="shorts"?26:22,fontWeight:900,letterSpacing:5,color:scene.accent??"#B36A3C"}}>{String(index+1).padStart(2,"0")} • {scene.action.label.toUpperCase()}</div>
   <div style={{marginTop:22,fontSize:captionSize,lineHeight:1.2,fontWeight:800}}>{scene.caption}</div>
  </div>
 </AbsoluteFill>;
};
export const SceneEngine:React.FC<{storyboard:Storyboard}>=({storyboard})=>{
 const metrics=getLayoutMetrics(storyboard.format); let offset=0;
 return <AbsoluteFill style={{background:storyboard.background??"#F7F2E8",fontFamily:"Arial, sans-serif",width:metrics.width,height:metrics.height}}>
  <div style={{position:"absolute",top:metrics.safeY,left:metrics.safeX,right:metrics.safeX,color:"#31564C"}}><div style={{fontSize:storyboard.format==="shorts"?30:24,fontWeight:900,letterSpacing:5}}>ALBIRUNI STUDIO</div><div style={{marginTop:18,fontSize:storyboard.format==="shorts"?42:34,fontWeight:900,lineHeight:1.1,color:"#183D35"}}>{storyboard.title}</div></div>
  {storyboard.scenes.map((scene,index)=>{const from=offset;offset+=scene.durationFrames;return <Sequence key={scene.id} from={from} durationInFrames={scene.durationFrames}><SceneView scene={scene} format={storyboard.format} index={index} previousCaption={index>0?storyboard.scenes[index-1].caption:undefined}/></Sequence>;})}
 </AbsoluteFill>;
};
export const storyboardDuration=(storyboard:Storyboard)=>storyboard.scenes.reduce((sum,scene)=>sum+scene.durationFrames,0);
