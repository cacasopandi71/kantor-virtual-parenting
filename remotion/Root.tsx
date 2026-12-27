import React from "react";
import { Composition } from "remotion";
import { ParentingShort, ParentingShortProps } from "./ParentingShort";

const sampleProps: ParentingShortProps = {
  title: "Belajar Mandiri Dimulai dari Hal Kecil",
  subtitle: "Dampingi anak mencoba, bukan mengambil alih.",
  sceneDurationFrames: 120,
  scenes: [
    { label: "BERI KESEMPATAN", caption: "Biarkan anak mencoba dengan caranya." },
    { label: "DAMPINGI DENGAN SABAR", caption: "Tawarkan bantuan saat anak membutuhkannya." },
    { label: "APRESIASI USAHANYA", caption: "Hargai proses, bukan hanya hasil." }
  ]
};

export const RemotionRoot: React.FC = () => (
  <Composition
    id="ParentingShort"
    component={ParentingShort}
    durationInFrames={sampleProps.scenes.length * sampleProps.sceneDurationFrames}
    fps={30}
    width={1080}
    height={1920}
    defaultProps={sampleProps}
    calculateMetadata={({ props }) => {
      const sceneCount = Math.min(Math.max(props.scenes.length, 1), 6);
      const sceneDurationFrames = Math.min(Math.max(props.sceneDurationFrames, 90), 180);
      return { durationInFrames: sceneCount * sceneDurationFrames };
    }}
  />
);
