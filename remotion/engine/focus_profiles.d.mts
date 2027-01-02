export declare const VISUAL_FOCUS_TARGETS: readonly ["balanced", "action", "child", "parent", "teacher"];
export declare const CHARACTER_DEPTHS: readonly ["background", "midground", "foreground"];
export type VisualFocusTarget = typeof VISUAL_FOCUS_TARGETS[number];
export type CharacterDepth = typeof CHARACTER_DEPTHS[number];
export declare function getVisualFocusStyle(target: string, entity: string, intensity?: number): { opacity: number; transform: string; filter: string };
export declare function getDepthLayerStyle(depth?: string): { zIndex: number; opacity: number; filter: string };
