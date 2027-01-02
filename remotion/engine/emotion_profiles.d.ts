import type { Emotion } from "./types";
export type EmotionVisualProfile = { expression: string; bodyLanguage: string; motion: string };
export const EMOTION_VISUAL_PROFILES: Record<Emotion, EmotionVisualProfile>;
export function getEmotionVisualProfile(emotion?: Emotion | string): EmotionVisualProfile;
