import React from "react";
import {
  AbsoluteFill,
  Audio,
  interpolate,
  Sequence,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig
} from "remotion";

export type ParentingShortProps = {
  title: string;
  subtitle: string;
  scenes: Array<{ label: string; caption: string }>;
  sceneDurationFrames: number;
};

const colors = ["#174C43", "#315B86", "#8A5638"];

const fitFontSize = (text: string, base: number, min: number, referenceLength: number) =>
  Math.max(min, Math.round(base * Math.min(1, referenceLength / Math.max(text.length, 1))));

const SceneCard: React.FC<{
  index: number;
  label: string;
  caption: string;
  sceneDurationFrames: number;
}> = ({ index, label, caption, sceneDurationFrames }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const entrance = spring({ frame, fps, config: { damping: 18, stiffness: 90 } });
  const opacity = interpolate(
    frame,
    [0, 12, sceneDurationFrames - 12, sceneDurationFrames],
    [0, 1, 1, 0],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );

  return (
    <div
      style={{
        position: "absolute",
        left: 90,
        top: 820,
        width: 900,
        minHeight: 330,
        padding: 54,
        boxSizing: "border-box",
        borderRadius: 42,
        color: "white",
        background: colors[index % colors.length],
        opacity,
        transform: `translateY(${interpolate(entrance, [0, 1], [70, 0])}px)`,
        boxShadow: "0 28px 70px rgba(0,0,0,.22)"
      }}
    >
      <div style={{ fontSize: 27, letterSpacing: 5, fontWeight: 800, opacity: 0.78 }}>
        LANGKAH {String(index + 1).padStart(2, "0")}
      </div>
      <div style={{ marginTop: 34, fontSize: fitFontSize(label, 54, 36, 24), lineHeight: 1.08, fontWeight: 900, overflowWrap: "anywhere" }}>
        {label}
      </div>
      <div style={{ marginTop: 24, fontSize: fitFontSize(caption, 34, 25, 58), lineHeight: 1.3, fontWeight: 500, overflowWrap: "anywhere" }}>
        {caption}
      </div>
    </div>
  );
};

export const ParentingShort: React.FC<ParentingShortProps> = ({
  title,
  subtitle,
  scenes,
  sceneDurationFrames
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const titleIn = spring({ frame, fps, config: { damping: 16, stiffness: 80 } });
  const safeDuration = Math.min(Math.max(sceneDurationFrames, 90), 180);
  const sceneFrames = safeDuration;

  return (
    <AbsoluteFill
      style={{
        background: "linear-gradient(155deg, #F7F2E8 0%, #E7EFE8 52%, #D8E5E0 100%)",
        fontFamily: "Arial, sans-serif",
        padding: "112px 90px",
        justifyContent: "space-between"
      }}
    >
      <Audio src={staticFile("test-tone.wav")} volume={0.12} />
      <div
        style={{
          transform: `translateY(${interpolate(titleIn, [0, 1], [55, 0])}px)`,
          opacity: titleIn
        }}
      >
        <div style={{ color: "#B36A3C", fontSize: 27, fontWeight: 900, letterSpacing: 8 }}>
          ALBIRUNI STUDIO
        </div>
        <div style={{ color: "#173D35", fontSize: fitFontSize(title, 78, 43, 34), lineHeight: 1.05, fontWeight: 900, marginTop: 42, overflowWrap: "anywhere" }}>
          {title}
        </div>
        <div style={{ color: "#48635A", fontSize: fitFontSize(subtitle, 37, 27, 62), lineHeight: 1.35, marginTop: 34, overflowWrap: "anywhere" }}>
          {subtitle}
        </div>
      </div>

      <div style={{ display: "flex", flexDirection: "column", gap: 24 }}>
        {scenes.slice(0, 6).map((scene, index) => (
          <Sequence key={`${index}-${scene.label}`} from={index * sceneFrames} durationInFrames={sceneFrames}>
            <SceneCard
              index={index}
              label={scene.label}
              caption={scene.caption}
              sceneDurationFrames={sceneFrames}
            />
          </Sequence>
        ))}
      </div>

      <div style={{ color: "#31564C", fontSize: 25, fontWeight: 800, letterSpacing: 3 }}>
        TUMBUH BERSAMA • BELAJAR SETIAP HARI
      </div>
    </AbsoluteFill>
  );
};
