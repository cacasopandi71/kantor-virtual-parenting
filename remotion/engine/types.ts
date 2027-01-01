export type CharacterRole = "child" | "parent" | "teacher";
export type CharacterPose = "neutral" | "reach" | "observe" | "help" | "celebrate" | "sit";
export type SceneLayout = "center-stage" | "split-stage" | "focus-card";
export type SceneAnimation = "gentle-enter" | "float" | "emphasis" | "still";
export type ActionKind = "choose-clothes" | "practice-dressing" | "observe-child" | "offer-help" | "celebrate" | "talk";
export type StoryCharacter = { id: string; role: CharacterRole; pose: CharacterPose; x: number; y: number; scale: number; color: string };
export type StoryScene = { id: string; durationFrames: number; layout: SceneLayout; animation: SceneAnimation; characters: StoryCharacter[]; action: { kind: ActionKind; label: string }; caption: string; accent?: string };
export type Storyboard = { version: 1; title: string; format: "shorts" | "longform"; fps: 30; background?: string; scenes: StoryScene[] };