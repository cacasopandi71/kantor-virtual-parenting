export declare const ATMOSPHERE_PRESETS: readonly ["neutral", "warm", "calm", "playful", "focused", "supportive"];
export type AtmospherePreset = typeof ATMOSPHERE_PRESETS[number];
export declare function getAtmosphereFrame(preset?: string, frame?: number, intensity?: number): { opacity: number; backgroundImage: string; backgroundColor: string };
