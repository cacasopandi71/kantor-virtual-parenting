import React from "react";
import { Composition } from "remotion";
import { ParentingShort, ParentingShortProps } from "./ParentingShort";
import { MediaContractShort, MediaContractProps, mediaContractDuration } from "./MediaContractShort";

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

const mediaProps: MediaContractProps = {
  title: "Uji Kontrak Media Lokal",
  sceneDurationFrames: 90,
  music: "music.wav",
  scenes: [
    { footage: "footage-0.mp4", narration: "narration-0.wav", label: "Beri kesempatan", caption: "Biarkan anak mencoba dengan caranya." },
    { footage: "footage-1.mp4", narration: "narration-1.wav", label: "Dampingi dengan sabar", caption: "Tawarkan bantuan ketika diperlukan." }
  ]
};

export const RemotionRoot: React.FC = () => (
  <>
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
    <Composition
      id="MediaContractShort"
      component={MediaContractShort}
      durationInFrames={mediaContractDuration(mediaProps)}
      fps={30}
      width={1080}
      height={1920}
      defaultProps={mediaProps}
      calculateMetadata={({ props }) => ({
        durationInFrames: mediaContractDuration(props)
      })}
    />
  </>
);
