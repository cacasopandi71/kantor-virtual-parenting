import React from "react";
import { Composition } from "remotion";
import { ParentingShort, ParentingShortProps } from "./ParentingShort";

const sampleProps: ParentingShortProps = {
  title: "Belajar Mandiri Dimulai dari Hal Kecil",
  subtitle: "Dampingi anak mencoba, bukan mengambil alih.",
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
    durationInFrames={360}
    fps={30}
    width={1080}
    height={1920}
    defaultProps={sampleProps}
  />
);
