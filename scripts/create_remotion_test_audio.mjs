import { mkdir, writeFile } from "node:fs/promises";

const sampleRate = 44100;
const seconds = 36;
const channels = 2;
const bitsPerSample = 16;
const dataBytes = sampleRate * seconds * channels * (bitsPerSample / 8);
const wav = Buffer.alloc(44 + dataBytes);

wav.write("RIFF", 0);
wav.writeUInt32LE(36 + dataBytes, 4);
wav.write("WAVE", 8);
wav.write("fmt ", 12);
wav.writeUInt32LE(16, 16);
wav.writeUInt16LE(1, 20);
wav.writeUInt16LE(channels, 22);
wav.writeUInt32LE(sampleRate, 24);
wav.writeUInt32LE(sampleRate * channels * bitsPerSample / 8, 28);
wav.writeUInt16LE(channels * bitsPerSample / 8, 32);
wav.writeUInt16LE(bitsPerSample, 34);
wav.write("data", 36);
wav.writeUInt32LE(dataBytes, 40);

await mkdir("public", { recursive: true });
await writeFile("public/test-tone.wav", wav);
console.log("Generated 36-second silent PCM WAV test track (maximum supported composition duration).");
