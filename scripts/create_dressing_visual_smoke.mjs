import { mkdir, copyFile, writeFile } from "node:fs/promises";
await mkdir("public/remotion-test",{recursive:true});
await copyFile("public/test-tone.wav","public/remotion-test/voice.wav");
await copyFile("public/test-tone.wav","public/remotion-test/music.wav");
const props={title:"P0.9.13 Biomechanics and Fabric Smoke Test",music:"music.wav",musicVolume:0.04,scenes:[{
  footage:"unused.mp4",narration:"voice.wav",narrationText:"Anak mencoba memasukkan tangan ke lengan baju.",
  label:"Latihan memasukkan tangan ke lengan baju",
  caption:"Siku menekuk, pergelangan menyesuaikan, jari menggenggam, dan kain meregang secara bertahap.",
  durationFrames:150,narrationFrames:145,cues:[],visualKind:"practice-dressing"
}]};
await writeFile("out/p0.9.13-dressing-props.json",JSON.stringify(props,null,2));
// Keep the legacy props path for P0.9.11 and P0.9.12 smoke workflows.
await writeFile("out/p0.9.11-dressing-props.json",JSON.stringify(props,null,2));
