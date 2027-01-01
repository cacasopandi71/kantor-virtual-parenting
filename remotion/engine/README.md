# Remotion Scene Engine (P0)

This is an isolated, data-driven visual engine. It is not connected to the production orchestrator.

## Input contract

Use `sample-storyboard.json` as the v1 example and `storyboard.schema.json` as the formal JSON Schema. A storyboard declares:

- Output format: `shorts` (1080×1920) or `longform` (1920×1080).
- Scene duration in frames at 30 FPS.
- Layout: `center-stage`, `split-stage`, or `focus-card`.
- Animation: `gentle-enter`, `float`, `emphasis`, or `still`.
- Characters with stable IDs, role, pose, position, scale, and clothing color.
- Parenting action and caption.

## Registries

- `CharacterRegistry`: reusable child, parent, and teacher actor components.
- `AnimationRegistry`: frame-based entrance, float, emphasis, and still motion.
- `LayoutEngine`: safe areas and stage/caption geometry for both formats.
- `ParentingVisuals`: initial parenting action illustrations.

## Validation

Run:

```bash
npm run remotion:validate:storyboard
npm run remotion:test:storyboard
npx remotion compositions remotion/index.ts
```

The workflow installs FFmpeg for ffprobe validation, validates the storyboard, discovers compositions, and renders a short synthetic visual smoke-test MP4. This is an isolated test artifact, not a production video.

## Current limitations

P0 provides reusable vector primitives and a JSON-driven scene timeline. It does not yet provide semantic storyboard generation from a script, audio/subtitle integration, character identity assets beyond the initial vector archetypes, visual semantic QC, or production renderer integration. The existing FFmpeg production path remains unchanged.
