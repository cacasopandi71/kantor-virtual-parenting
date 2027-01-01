import React from "react";
import { ParentingIllustratedShort, IllustratedPilotProps } from "./ParentingIllustratedShort";
import { Composition } from "remotion";
import { ParentingShort, ParentingShortProps } from "./ParentingShort";
import { MediaContractShort, MediaContractProps, mediaContractDuration } from "./MediaContractShort";
import { DynamicMediaContract, DynamicMediaProps, dynamicMediaDuration } from "./DynamicMediaContract";
import { SceneEngineComposition } from "./SceneEngineComposition";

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
  title: "Uji Kontrak Media Lokal", sceneDurationFrames: 90, music: "music.wav",
  scenes: [
    { footage: "footage-0.mp4", narration: "narration-0.wav", label: "Beri kesempatan", caption: "Biarkan anak mencoba dengan caranya." },
    { footage: "footage-1.mp4", narration: "narration-1.wav", label: "Dampingi dengan sabar", caption: "Tawarkan bantuan ketika diperlukan." }
  ]
};

const illustratedPilotProps: IllustratedPilotProps = {
  title: "Belajar Mandiri: Beri Anak Kesempatan Mencoba",
  audio: "remotion-test/pilot-narration.mp3",
  sceneDurationFrames: 270,
  scenes: [
    { label: "MULAI DARI PILIHAN SEDERHANA", caption: "Ajak anak memilih di antara dua pakaian yang nyaman.", illustration: "choose" },
    { label: "BERI WAKTU UNTUK MENCOBA", caption: "Biarkan anak berlatih dengan kecepatannya sendiri.", illustration: "practice" },
    { label: "BANTU TANPA MENGAMBIL ALIH", caption: "Tawarkan bantuan saat anak benar-benar memerlukannya.", illustration: "help" },
    { label: "HARGAI SETIAP USAHA", caption: "Apresiasi proses belajar, bukan hanya hasil akhirnya.", illustration: "praise" }
  ],
  cues: []
};

const dynamicProps: DynamicMediaProps = {
  title: "Uji Sinkronisasi Narasi dan Subtitle", music: "music.wav", musicVolume: 0.12,
  scenes: [
    { footage:"footage-0.mp4", narration:"narration-0.wav", narrationText:"Beri kesempatan anak mencoba dengan caranya sendiri.", label:"Beri kesempatan", caption:"Biarkan anak mencoba dengan caranya.", narrationFrames:90, durationFrames:101, cues:[{text:"Beri kesempatan anak mencoba",startFrame:0,durationFrames:38},{text:"dengan caranya sendiri.",startFrame:38,durationFrames:52}] },
    { footage:"footage-1.mp4", narration:"narration-1.wav", narrationText:"Dampingi dengan sabar dan tawarkan bantuan ketika diperlukan.", label:"Dampingi dengan sabar", caption:"Tawarkan bantuan ketika diperlukan.", narrationFrames:90, durationFrames:101, cues:[{text:"Dampingi dengan sabar dan tawarkan",startFrame:0,durationFrames:53},{text:"bantuan ketika diperlukan.",startFrame:53,durationFrames:37}] }
  ]
};

export const RemotionRoot: React.FC = () => (
  <>
    <Composition id="ParentingShort" component={ParentingShort} durationInFrames={sampleProps.scenes.length * sampleProps.sceneDurationFrames}
      fps={30} width={1080} height={1920} defaultProps={sampleProps}
      calculateMetadata={({ props }) => ({ durationInFrames: Math.min(Math.max(props.scenes.length,1),6) * Math.min(Math.max(props.sceneDurationFrames,90),180) })} />
    <Composition id="MediaContractShort" component={MediaContractShort} durationInFrames={mediaContractDuration(mediaProps)}
      fps={30} width={1080} height={1920} defaultProps={mediaProps}
      calculateMetadata={({ props }) => ({ durationInFrames: mediaContractDuration(props) })} />
    <Composition id="ParentingIllustratedShort" component={ParentingIllustratedShort}
      durationInFrames={illustratedPilotProps.scenes.length * illustratedPilotProps.sceneDurationFrames}
      fps={30} width={1080} height={1920} defaultProps={illustratedPilotProps}
      calculateMetadata={({ props }) => ({ durationInFrames: props.scenes.length * props.sceneDurationFrames })} />
    <Composition id="DynamicMediaContract" component={DynamicMediaContract} durationInFrames={dynamicMediaDuration(dynamicProps)}
      fps={30} width={1080} height={1920} defaultProps={dynamicProps}
      calculateMetadata={({ props }) => ({ durationInFrames: dynamicMediaDuration(props) })} />
    <SceneEngineComposition />
  </>
);
