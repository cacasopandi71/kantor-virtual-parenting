import React from "react";
import { SleeveInsertionIllustration } from "./SleeveInsertionIllustration";
import { AbsoluteFill, Audio, Loop, OffthreadVideo, Sequence, staticFile, useCurrentFrame } from "remotion";

export type TimedCue = { text: string; startFrame: number; durationFrames: number };
export type SemanticVisualKind = "choose-clothes" | "practice-dressing" | "offer-help" | "celebrate" | "observe-child";
export type TimedScene = {
  footage: string; narration: string; narrationText: string;
  label: string; caption: string; durationFrames: number; narrationFrames: number;
  cues: TimedCue[]; visualKind?: SemanticVisualKind;
};
export type DynamicMediaProps = { title: string; scenes: TimedScene[]; music: string; musicVolume: number };

export const dynamicMediaDuration = (props: DynamicMediaProps) =>
  props.scenes.reduce((sum, scene) => sum + scene.durationFrames, 0);

const palette = { child: "#A8C8D8", parent: "#D98252", ink: "#183D35", skin: "#C98F6C", floor: "#DDECE2", wood: "#B48A67" };

const Person: React.FC<{x:number;y:number;scale:number;color:string;frame:number;pose:"reach"|"observe"|"help"|"celebrate"}> = ({x,y,scale,color,frame,pose}) => {
  const bob = Math.sin(frame/16+x/90)*2.5;
  const arm = pose==="reach" ? "M-25 -24 Q-62 -58 -74 -83" : pose==="help" ? "M-25 -24 Q-57 -45 -76 -56" : pose==="celebrate" ? "M-25 -24 Q-62 -75 -54 -98" : "M-25 -24 Q-52 2 -65 20";
  const other = pose==="celebrate" ? "M25 -24 Q62 -75 54 -98" : "M25 -24 Q52 2 65 20";
  return <g transform={`translate(${x} ${y+bob}) scale(${scale})`}>
    <path d="M-19 38 L-22 105 M19 38 L22 105" stroke="#36564B" strokeWidth="18" strokeLinecap="round"/>
    <rect x="-34" y="-45" width="68" height="88" rx="22" fill={color}/>
    <path d={arm} stroke={palette.skin} strokeWidth="13" fill="none" strokeLinecap="round"/>
    <path d={other} stroke={palette.skin} strokeWidth="13" fill="none" strokeLinecap="round"/>
    <circle cx="0" cy="-77" r="29" fill={palette.skin}/>
    <path d="M-29 -83 Q-27 -116 0 -113 Q28 -111 30 -81 Q9 -100 -8 -98Z" fill="#493B35"/>
    <circle cx="-10" cy="-77" r="3" fill={palette.ink}/><circle cx="10" cy="-77" r="3" fill={palette.ink}/>
    <path d={pose==="celebrate"?"M-9 -63 Q0 -52 9 -63":"M-7 -62 Q0 -57 7 -62"} stroke="#7D4A3A" strokeWidth="2.6" fill="none" strokeLinecap="round"/>
  </g>;
};

const Shirt: React.FC<{x:number;y:number;color:string;frame:number;scale?:number}> = ({x,y,color,frame,scale=1}) => (
  <g transform={`translate(${x} ${y+Math.sin(frame/13+x)*3}) scale(${scale})`}>
    <path d="M-24 -34 L-48 -20 L-65 4 L-46 18 L-31 2 L-30 52 L30 52 L31 2 L46 18 L65 4 L48 -20 L24 -34 Q0 -18 -24 -34Z" fill={color} stroke="#8C715D" strokeWidth="4" strokeLinejoin="round"/>
    <path d="M-11 -28 Q0 -12 11 -28" stroke="#FFF8EA" strokeWidth="4" fill="none"/>
  </g>
);

export const SemanticParentingIllustration: React.FC<{kind:SemanticVisualKind;label:string}> = ({kind,label}) => {
  const frame=useCurrentFrame();
  if (kind === "practice-dressing") return <SleeveInsertionIllustration label={label}/>;
  const pulse=1+Math.sin(frame/11)*0.025;
  return <svg viewBox="0 0 900 570" width="100%" height="100%" role="img" aria-label={`Ilustrasi ${label}`}>
    <defs><linearGradient id="adapter-room" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stopColor="#FFF0DB"/><stop offset="100%" stopColor="#DCECE3"/></linearGradient></defs>
    <rect x="18" y="18" width="864" height="534" rx="42" fill="url(#adapter-room)"/>
    <circle cx="770" cy="100" r="42" fill="#F2C27C" opacity=".85"/>
    <path d="M48 460 Q450 430 852 460 L852 520 L48 520Z" fill={palette.floor}/>
    {(kind==="choose-clothes") && <>
      <path d="M95 110 H310 V430 H95Z" fill="#F4E6D2" stroke={palette.wood} strokeWidth="10"/>
      <path d="M125 155 H280 M155 155 V190 M245 155 V190" stroke={palette.wood} strokeWidth="8" strokeLinecap="round"/>
      <Shirt x={170} y={275} color={palette.child} frame={frame} scale={1.1}/>
      <Shirt x={250} y={275} color={palette.parent} frame={frame} scale={1.1}/>
      <Person x={500} y={420} scale={1.05} color={palette.child} frame={frame} pose="reach"/>
      <Person x={715} y={420} scale={.88} color={palette.parent} frame={frame} pose="observe"/>
      <path d="M410 230 Q445 190 480 230" stroke={palette.parent} strokeWidth="8" fill="none" strokeLinecap="round"/>
    </>}
    {(kind==="practice-dressing") && <>
      <rect x="170" y="360" width="560" height="22" rx="11" fill={palette.wood}/>
      <path d="M210 382 V470 M690 382 V470" stroke={palette.wood} strokeWidth="15"/>
      <Person x={440} y={430} scale={1.15} color={palette.child} frame={frame} pose="reach"/>
      <Shirt x={610} y={315} color={palette.parent} frame={frame} scale={1.25}/>
      <path d="M565 235 Q610 185 655 235" stroke={palette.parent} strokeWidth="9" fill="none" strokeLinecap="round"/>
      <circle cx="610" cy="180" r={25*pulse} fill="#FFFDF7" stroke={palette.parent} strokeWidth="7"/>
      <path d="M600 180 H620 M610 170 V190" stroke={palette.parent} strokeWidth="5" strokeLinecap="round"/>
    </>}
    {(kind==="offer-help") && <>
      <Person x={365} y={430} scale={1.12} color={palette.child} frame={frame} pose="reach"/>
      <Person x={620} y={430} scale={1.0} color={palette.parent} frame={frame} pose="help"/>
      <Shirt x={490} y={260} color="#B8A9D8" frame={frame}/>
      <circle cx="490" cy="185" r="34" fill="#FFFDF7" stroke={palette.parent} strokeWidth="7"/>
      <path d="M490 166 V204 M471 185 H509" stroke={palette.parent} strokeWidth="7" strokeLinecap="round"/>
      <path d="M545 180 Q575 145 605 180" stroke="#F2C27C" strokeWidth="8" fill="none" strokeLinecap="round"/>
    </>}
    {(kind==="celebrate") && <>
      <Person x={365} y={430} scale={1.12} color={palette.child} frame={frame} pose="celebrate"/>
      <Person x={585} y={430} scale={1.0} color={palette.parent} frame={frame} pose="celebrate"/>
      {[300,455,650].map((x,i)=><path key={i} d={`M${x} 170 l14 30 30 14 -30 14 -14 30 -14 -30 -30 -14 30 -14Z`} fill={i===1?palette.parent:"#F2C27C"}/>)}
      <circle cx="455" cy="105" r={30*pulse} fill="#FFFDF7" stroke={palette.parent} strokeWidth="7"/>
      <path d="M442 105 L452 116 L470 93" stroke={palette.parent} strokeWidth="7" fill="none" strokeLinecap="round" strokeLinejoin="round"/>
    </>}
    {(kind==="observe-child") && <>
      <rect x="260" y="340" width="380" height="18" rx="9" fill={palette.wood}/>
      <path d="M300 358 V470 M600 358 V470" stroke={palette.wood} strokeWidth="15"/>
      <Person x={430} y={430} scale={1.1} color={palette.child} frame={frame} pose="reach"/>
      <Person x={700} y={430} scale={.95} color={palette.parent} frame={frame} pose="observe"/>
      <path d="M640 205 Q680 165 720 205" stroke={palette.parent} strokeWidth="8" fill="none" strokeLinecap="round"/>
    </>}
  </svg>;
};

export const DynamicMediaContract: React.FC<DynamicMediaProps> = ({ title, scenes, music, musicVolume }) => {
  const totalDurationInFrames = dynamicMediaDuration({ title, scenes, music, musicVolume });
  let offset = 0;
  return (
    <AbsoluteFill style={{ backgroundColor: "#102D28", fontFamily: "Arial, sans-serif" }}>
      {scenes.map((scene, index) => {
        const from = offset;
        offset += scene.durationFrames;
        return (
          <Sequence key={scene.footage + index} from={from} durationInFrames={scene.durationFrames}>
            <AbsoluteFill>
              {scene.visualKind
                ? <AbsoluteFill style={{ padding: "210px 72px 300px", justifyContent: "center", alignItems: "center" }}>
                    <SemanticParentingIllustration kind={scene.visualKind} label={scene.label}/>
                  </AbsoluteFill>
                : <Loop durationInFrames={scene.durationFrames}>
                    <OffthreadVideo src={staticFile(`remotion-test/${scene.footage}`)} muted
                      style={{ width: "100%", height: "100%", objectFit: "cover" }} />
                  </Loop>}
              <AbsoluteFill style={{ justifyContent: "flex-end", padding: 88, background: "linear-gradient(transparent 42%, rgba(0,0,0,.84))" }}>
                <div style={{ color: "#F2C18D", fontSize: 28, fontWeight: 800, letterSpacing: 5 }}>ALBIRUNI STUDIO</div>
                <div style={{ color: "white", fontSize: 64, fontWeight: 900, marginTop: 24 }}>{scene.label}</div>
                <div style={{ color: "white", fontSize: 34, marginTop: 18, lineHeight: 1.25 }}>{scene.caption}</div>
              </AbsoluteFill>
              <Audio src={staticFile(`remotion-test/${scene.narration}`)} />
              {scene.cues.map((cue, cueIndex) => (
                <Sequence key={cueIndex} from={cue.startFrame} durationInFrames={cue.durationFrames}>
                  <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", padding: 90, pointerEvents: "none" }}>
                    <div style={{ color: "white", backgroundColor: "rgba(0,0,0,.68)", padding: "18px 28px", borderRadius: 18, fontSize: 38, fontWeight: 700, textAlign: "center", lineHeight: 1.25 }}>
                      {cue.text}
                    </div>
                  </AbsoluteFill>
                </Sequence>
              ))}
            </AbsoluteFill>
          </Sequence>
        );
      })}
      <Loop durationInFrames={totalDurationInFrames}>
        <Audio src={staticFile(`remotion-test/${music}`)} volume={musicVolume} />
      </Loop>
      <AbsoluteFill style={{ pointerEvents: "none", padding: 44, justifyContent: "flex-start" }}>
        <div style={{ color: "white", fontSize: 24, fontWeight: 700, textShadow: "0 2px 8px #000" }}>{title}</div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
