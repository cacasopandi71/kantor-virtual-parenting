import React from "react";
import { AbsoluteFill, Audio, Loop, OffthreadVideo, Sequence, staticFile } from "remotion";

export type TimedCue = { text: string; startFrame: number; durationFrames: number };
export type TimedScene = {
  footage: string; narration: string; narrationText: string;
  label: string; caption: string; durationFrames: number; narrationFrames: number;
  cues: TimedCue[];
};
export type DynamicMediaProps = { title: string; scenes: TimedScene[]; music: string; musicVolume: number };

export const dynamicMediaDuration = (props: DynamicMediaProps) =>
  props.scenes.reduce((sum, scene) => sum + scene.durationFrames, 0);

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
              <Loop durationInFrames={scene.durationFrames}>
                <OffthreadVideo src={staticFile(`remotion-test/${scene.footage}`)} muted
                  style={{ width: "100%", height: "100%", objectFit: "cover" }} />
              </Loop>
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
