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

export type SceneLayout = "card" | "quote" | "checklist";

export type ParentingShortProps = {
  title: string;
  subtitle: string;
  scenes: Array<{ label: string; caption: string; layout?: SceneLayout }>;
  sceneDurationFrames: number;
};

const colors = ["#174C43", "#315B86", "#8A5638"];
const accents = ["#E9B77E", "#A9C9EA", "#F0C4A8"];

const fitFontSize = (text: string, base: number, min: number, referenceLength: number) =>
  Math.max(min, Math.round(base * Math.min(1, referenceLength / Math.max(text.length, 1))));

const SceneCard: React.FC<{
  index: number;
  label: string;
  caption: string;
  layout: SceneLayout;
  sceneDurationFrames: number;
}> = ({ index, label, caption, layout, sceneDurationFrames }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const entrance = spring({ frame, fps, config: { damping: 18, stiffness: 90 } });
  const opacity = interpolate(
    frame,
    [0, 12, sceneDurationFrames - 12, sceneDurationFrames],
    [0, 1, 1, 0],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );
  const exitProgress = interpolate(
    frame,
    [sceneDurationFrames - 12, sceneDurationFrames],
    [0, 1],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );
  const verticalOffset = interpolate(entrance, [0, 1], [70, 0]) - exitProgress * 48;
  const dark = layout !== "quote";
  const background = layout === "quote" ? "#FFFDF8" : colors[index % colors.length];
  const foreground = dark ? "#FFFFFF" : "#173D35";
  const accent = accents[index % accents.length];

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
        borderRadius: layout === "quote" ? 18 : 42,
        borderLeft: layout === "quote" ? `12px solid ${accent}` : "none",
        color: foreground,
        background,
        opacity,
        transform: `translateY(${verticalOffset}px) scale(${interpolate(entrance, [0, 1], [0.97, 1])})`,
        boxShadow: "0 28px 70px rgba(0,0,0,.18)"
      }}
    >
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
        <div style={{ fontSize: 25, letterSpacing: 4, fontWeight: 800, opacity: 0.78 }}>
          {layout === "quote" ? "PESAN HARI INI" : layout === "checklist" ? "COBA LAKUKAN" : "LANGKAH"}
          {" "}{String(index + 1).padStart(2, "0")}
        </div>
        <div style={{ width: 72, height: 8, borderRadius: 8, background: accent }} />
      </div>
      <div style={{
        marginTop: 34,
        fontSize: fitFontSize(label, layout === "quote" ? 58 : 54, 34, 24),
        lineHeight: 1.08,
        fontWeight: 900,
        overflowWrap: "anywhere",
        color: foreground
      }}>
        {layout === "quote" ? `“${label}”` : label}
      </div>
      <div style={{
        marginTop: 24,
        padding: layout === "checklist" ? "20px 24px" : 0,
        borderRadius: 16,
        background: layout === "checklist" ? "rgba(255,255,255,.14)" : "transparent",
        fontSize: fitFontSize(caption, 34, 24, 58),
        lineHeight: 1.3,
        fontWeight: 500,
        overflowWrap: "anywhere",
        color: foreground
      }}>
        {layout === "checklist" ? `✓  ${caption}` : caption}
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
  const safeScenes = scenes.slice(0, 6);
  const totalFrames = Math.max(1, safeScenes.length * sceneFrames);
  const progress = interpolate(frame, [0, totalFrames], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp"
  });
  const activeScene = Math.min(
    safeScenes.length,
    Math.floor(frame / sceneFrames) + 1
  );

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
        {safeScenes.map((scene, index) => {
          const isFirst = index === 0;
          const sequenceStart = Math.max(0, index * sceneFrames - (isFirst ? 0 : 12));
          const sequenceDuration = isFirst ? sceneFrames : sceneFrames + 12;
          return (
            <Sequence
              key={`${index}-${scene.label}`}
              from={sequenceStart}
              durationInFrames={sequenceDuration}
            >
              <SceneCard
                index={index}
                label={scene.label}
                caption={scene.caption}
                layout={scene.layout ?? (["card", "quote", "checklist"] as SceneLayout[])[index % 3]}
                sceneDurationFrames={sequenceDuration}
              />
            </Sequence>
          );
        })}
      </div>

      <div style={{ color: "#31564C", fontSize: 25, fontWeight: 800, letterSpacing: 3 }}>
        TUMBUH BERSAMA • BELAJAR SETIAP HARI
      </div>

      <div style={{ position: "absolute", left: 90, right: 90, bottom: 62 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
          <div style={{ color: "#48635A", fontSize: 18, fontWeight: 800, letterSpacing: 2 }}>
            ADEGAN {String(activeScene).padStart(2, "0")} / {String(safeScenes.length).padStart(2, "0")}
          </div>
          <div style={{ color: "#48635A", fontSize: 18, fontWeight: 800 }}>
            {Math.round(progress * 100)}%
          </div>
        </div>
        <div style={{ height: 8, borderRadius: 8, background: "rgba(49,86,76,.16)", overflow: "hidden" }}>
          <div style={{ width: `${progress * 100}%`, height: "100%", borderRadius: 8, background: "#B36A3C" }} />
        </div>
      </div>
    </AbsoluteFill>
  );
};
