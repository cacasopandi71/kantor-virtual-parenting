# Remotion Scene Engine (P0)

This is an isolated, data-driven visual engine. It is not connected to the production orchestrator.

## Input contract

Use `sample-storyboard.json` as the v1 example and `storyboard.schema.json` as the formal JSON Schema. A storyboard declares:

- Output format: `shorts` (1080×1920) or `longform` (1920×1080).
- Scene duration in frames at 30 FPS.
- Layout: `center-stage`, `split-stage`, or `focus-card`.
- Animation: `gentle-enter`, `float`, `emphasis`, or `still`.
- Optional entrance transition: `cut`, `fade`, `slide-left`, `slide-right`, or `zoom`, with a bounded duration of 1–30 frames.
- Characters with stable IDs, role, pose, position, scale, and clothing color.
- Parenting action and caption.

## Registries

- `CharacterRegistry`: reusable child, parent, and teacher actor components.
- `AnimationRegistry`: frame-based entrance, float, emphasis, and still motion.
- `TransitionProfiles`: deterministic scene entrance transitions, separate from character motion and scene animation.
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

P0 provides reusable vector primitives and a JSON-driven scene timeline. It does not yet provide production orchestrator integration, audio/subtitle integration, character identity assets beyond the initial vector archetypes, visual semantic QC, or production renderer integration. The existing FFmpeg production path remains unchanged.

## Semantic storyboard generator (P0.2)

The deterministic Indonesian-language generator converts a parenting script into the existing v1 storyboard JSON contract. It maps semantic cues to parenting actions, child/parent poses, layouts, and animation presets, then writes a separate decision report for review.

Example:

```bash
node scripts/generate_storyboard.mjs remotion/engine/sample-parenting-script.txt --title "Belajar Mandiri" --format shorts --out remotion/engine/generated-storyboard.json
node scripts/validate_storyboard.mjs remotion/engine/generated-storyboard.json
npm run remotion:test:storyboard
```

The generator is deliberately rule-based and reproducible; it does not call paid APIs or an external model. Its report makes each scene decision traceable to its source sentence. Ambiguous sentences use a safe conversation fallback. The current Indonesian semantic lexicon is a baseline and should be expanded with reviewed examples before production integration.

## Narrative understanding (P0.2 extension)

The semantic report classifies each sentence by parenting context, emotional tone, causal/contrast/sequence relation to the previous sentence, and explicit parenting strategies. Strategy cues are emitted for reviewer inspection; the deterministic lexical classifier is not a substitute for human review.

## Emotion-to-performance mapping (P0.3)

Each generated scene carries its detected emotion into the storyboard. `EmotionRegistry` maps that label to reusable facial-expression, body-language, and subtle-motion profiles. Parent actors use supportive responses when a child is sad, frustrated, or anxious. This is a stylized vector baseline, not a diagnosis of a real child's emotional state.

## Character micro-motion (P0.4)

Character actors use deterministic, bounded frame-based breathing, head tilt, body movement, arm movement, and blinking. Character IDs provide stable phase offsets so actors do not move in lockstep. Motion calculations are pure functions and covered by regression tests.

## Scene transitions (P0.5)

Each scene may declare an optional `transition` object. The transition applies to that scene's entrance only; the first scene defaults to a hard cut. Supported presets are:

- `cut`: immediate scene change.
- `fade`: short opacity ramp.
- `slide-left` / `slide-right`: restrained horizontal entrance.
- `zoom`: subtle scale-and-opacity entrance.

Transition duration is validated from 1 to 30 frames and must remain shorter than the scene. Missing transition settings preserve the legacy hard-cut behavior. P0.5 deliberately keeps the existing non-overlapping `Sequence` timeline: total duration and frame count remain unchanged, there is no hidden overlap, and transitions do not alter character micro-motion or animation presets. The transition evaluator is deterministic and independent of wall-clock time.

Run the full suite with:

```bash
npm run remotion:validate:storyboard
npm run remotion:test:storyboard
```
