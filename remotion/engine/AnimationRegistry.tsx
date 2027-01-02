import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import type { SceneAnimation } from "./types";
export type AnimationStyle = { opacity: number; transform: string };
export const AnimationRegistry: Record<SceneAnimation, (frame: number, fps: number) => AnimationStyle> = {
  "gentle-enter": (frame, fps) => { const p = spring({ frame, fps, config: { damping: 18, stiffness: 85, mass: 0.8 } }); return { opacity: p, transform: `translateY(${interpolate(p,[0,1],[34,0])}px) scale(${interpolate(p,[0,1],[0.94,1])})` }; },
  float: frame => ({ opacity: 1, transform: `translateY(${Math.sin(frame/17)*7}px)` }),
  emphasis: (frame, fps) => { const p = spring({ frame, fps, config: { damping: 12, stiffness: 110 } }); return { opacity: 1, transform: `scale(${interpolate(p,[0,1],[0.86,1])})` }; },
  still: () => ({ opacity: 1, transform: "none" })
};
export const useSceneAnimation = (kind: SceneAnimation, duration: number): AnimationStyle => {
  const frame = useCurrentFrame(); const { fps } = useVideoConfig();
  const enter = AnimationRegistry[kind](frame, fps);
  const fade = interpolate(frame,[Math.max(0,duration-10),duration],[1,0.94],{extrapolateLeft:"clamp",extrapolateRight:"clamp"});
  return { opacity: enter.opacity * fade, transform: enter.transform };
};