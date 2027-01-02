export declare const CAMERA_MOVEMENTS: readonly ["static", "push-in", "pull-out", "pan-left", "pan-right"];
export type CameraMovement = typeof CAMERA_MOVEMENTS[number];
export declare function getSceneCameraFrame(type: string, frame: number, sceneDurationFrames: number, intensity?: number): {
  transform: string;
  progress: number;
};
