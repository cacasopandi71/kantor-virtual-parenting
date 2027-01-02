import type { StoryScene, StoryProp, StoryInteraction } from "./types";
export function resolveSceneChoreography(scene: StoryScene, context?: { previousCaption?: string }): { props: StoryProp[]; interactions: StoryInteraction[]; source: "explicit-or-empty" | "mixed-explicit" | "semantic-auto" };
export function getChoreographyProgress(frame: number, index: number, total: number, durationFrames: number, maxProgress?: number): number;
