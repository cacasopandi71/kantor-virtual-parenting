export const EMOTION_VISUAL_PROFILES = {
  neutral: { expression: "neutral", bodyLanguage: "balanced", motion: "gentle-breathe" },
  frustrated: { expression: "furrowed-brows", bodyLanguage: "tense-shoulders", motion: "contained-shift" },
  sad: { expression: "drooping-eyes", bodyLanguage: "slumped-posture", motion: "gentle-sway" },
  anxious: { expression: "wide-alert-eyes", bodyLanguage: "guarded-posture", motion: "small-shift" },
  proud: { expression: "bright-smile", bodyLanguage: "upright-open", motion: "gentle-rise" },
  curious: { expression: "focused-eyes", bodyLanguage: "lean-forward", motion: "attentive-tilt" },
  calm: { expression: "soft-smile", bodyLanguage: "relaxed-open", motion: "gentle-breathe" },
  tense: { expression: "tight-mouth", bodyLanguage: "rigid-posture", motion: "restrained-shift" }
};
export const getEmotionVisualProfile = (emotion) =>
  EMOTION_VISUAL_PROFILES[emotion] ?? EMOTION_VISUAL_PROFILES.neutral;
