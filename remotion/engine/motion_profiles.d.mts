export type CharacterMotion = "gentle-breathe" | "contained-shift" | "gentle-sway" | "small-shift" | "gentle-rise" | "attentive-tilt" | "restrained-shift";
export type CharacterMotionFrame = { bob: number; headTilt: number; breathScale: number; blinkScale: number; armOffset: number };
export function getCharacterMotionFrame(motion: CharacterMotion | string, frame: number, phase?: number): CharacterMotionFrame;
export const SUPPORTED_CHARACTER_MOTIONS: readonly CharacterMotion[];
