import React from "react";
import { Composition } from "remotion";
import sample from "./engine/sample-storyboard.json";
import { SceneEngine, storyboardDuration } from "./engine/SceneEngine";
import type { Storyboard } from "./engine/types";
const storyboard=sample as Storyboard;
export const SceneEngineComposition:React.FC=()=> <Composition id="AlbiruniSceneEngine" component={SceneEngine} durationInFrames={storyboardDuration(storyboard)} fps={30} width={1080} height={1920} defaultProps={{storyboard}} calculateMetadata={({props})=>({durationInFrames:storyboardDuration(props.storyboard),width:props.storyboard.format==="shorts"?1080:1920,height:props.storyboard.format==="shorts"?1920:1080,fps:30})}/>;