import React from "react";
import { AbsoluteFill, Audio, OffthreadVideo, Sequence, staticFile } from "remotion";

export type MediaScene = {
  footage: string;
  narration: string;
  label: string;
  caption: string;
};
export type MediaContractProps = {
  title: string;
  scenes: MediaScene[];
  sceneDurationFrames: number;
  music: string;
};

export const MediaContractShort: React.FC<MediaContractProps> = ({
  title, scenes, sceneDurationFrames, music
}) => {
  const totalFrames = scenes.length * sceneDurationFrames;
  return (
    <AbsoluteFill style={{ backgroundColor: "#102D28", fontFamily: "Arial, sans-serif" }}>
      {scenes.map((scene, index) => (
        <Sequence key={scene.footage + index} from={index * sceneDurationFrames} durationInFrames={sceneDurationFrames}>
          <AbsoluteFill>
            <OffthreadVideo
              src={staticFile(`remotion-test/${scene.footage}`)}
              muted
              style={{ width: "100%", height: "100%", objectFit: "cover" }}
            />
            <AbsoluteFill style={{ justifyContent: "flex-end", padding: 88, background: "linear-gradient(transparent 45%, rgba(0,0,0,.82))" }}>
              <div style={{ color: "#F2C18D", fontSize: 28, fontWeight: 800, letterSpacing: 5 }}>ALBIRUNI STUDIO</div>
              <div style={{ color: "white", fontSize: 64, fontWeight: 900, marginTop: 24 }}>{scene.label}</div>
              <div style={{ color: "white", fontSize: 34, marginTop: 18, lineHeight: 1.25 }}>{scene.caption}</div>
            </AbsoluteFill>
            <Audio src={staticFile(`remotion-test/${scene.narration}`)} />
          </AbsoluteFill>
        </Sequence>
      ))}
      <Audio src={staticFile(`remotion-test/${music}`)} volume={0.08} />
      <AbsoluteFill style={{ pointerEvents: "none", padding: 44, justifyContent: "flex-start" }}>
        <div style={{ color: "white", fontSize: 24, fontWeight: 700, textShadow: "0 2px 8px #000" }}>{title}</div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

export const mediaContractDuration = (props: MediaContractProps) =>
  props.scenes.length * props.sceneDurationFrames;
