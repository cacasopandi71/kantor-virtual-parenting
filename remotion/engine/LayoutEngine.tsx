import type { CSSProperties } from "react";
import type { SceneLayout, Storyboard } from "./types";
export type LayoutMetrics = { width:number; height:number; safeX:number; safeY:number; stageTop:number; stageHeight:number; captionBottom:number };
export const getLayoutMetrics = (format: Storyboard["format"]): LayoutMetrics => format === "shorts"
  ? {width:1080,height:1920,safeX:76,safeY:100,stageTop:300,stageHeight:980,captionBottom:250}
  : {width:1920,height:1080,safeX:130,safeY:70,stageTop:130,stageHeight:660,captionBottom:90};
export const getSceneLayoutStyle = (layout:SceneLayout, metrics:LayoutMetrics):CSSProperties => {
 const base:CSSProperties={position:"absolute",left:metrics.safeX,right:metrics.safeX,top:metrics.stageTop,height:metrics.stageHeight,display:"flex",alignItems:"center",justifyContent:"center",overflow:"hidden",borderRadius:42};
 if(layout==="split-stage") return {...base,justifyContent:"space-around",padding:"0 4%"};
 if(layout==="focus-card") return {...base,left:metrics.safeX*1.4,right:metrics.safeX*1.4,background:"rgba(255,255,255,0.48)",boxShadow:"0 24px 70px rgba(24,61,53,0.10)"};
 return base;
};
export const getCharacterPosition=(x:number,y:number,metrics:LayoutMetrics)=>({left:`${x}%`,top:`${y}%`,position:"absolute" as const,transform:"translate(-50%,-50%)",width:metrics.width*0.24,height:metrics.stageHeight*0.8});