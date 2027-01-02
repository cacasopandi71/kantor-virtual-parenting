export declare const SCENE_TRANSITIONS: readonly ["cut", "fade", "slide-left", "slide-right", "zoom"];
export type SceneTransition = typeof SCENE_TRANSITIONS[number];
export declare function getSceneTransitionFrame(type: string, frame: number, durationFrames?: number): {
  opacity: number;
  transform: string;
  progress: number;
};
