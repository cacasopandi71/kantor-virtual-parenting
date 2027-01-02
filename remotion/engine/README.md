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

The semantic report now classifies each sentence by parenting context (self-care, learning, play, transition, emotion regulation, social interaction, or general), detected emotional tone, causal/contrast/sequence relation to the previous sentence, and explicit parenting strategies. Strategy cues include validating emotions, offering limited choices, waiting and observing, stepwise scaffolding, encouraging autonomy, praising effort, setting gentle boundaries, and co-regulation.

These annotations are emitted in the generator's decision report so reviewers can inspect why a scene was selected. The storyboard v1 JSON contract remains unchanged for compatibility with the existing Remotion Scene Engine. Ambiguous language is handled conservatively by the existing neutral visual fallback; this deterministic lexical classifier is not a substitute for human review.

## Emotion-to-performance mapping (P0.3)

Each generated scene now carries its detected emotion into the storyboard. `EmotionRegistry` maps that label to a reusable facial-expression, body-language, and subtle-motion profile. `CharacterRegistry` renders brows, eyes, mouth, shoulder posture, and arm stance from the profile. Parent actors use a supportive response: a gentle, relaxed expression when a child is sad, frustrated, or anxious, and an open celebratory posture when the child feels proud.

The emotion field is optional and defaults to neutral at render time, preserving compatibility with P0/P0.2 sample and legacy storyboards. This is a stylized vector baseline, not a diagnosis of a real child's emotional state; review the semantic label and resulting scene before production use.

## Character micro-motion (P0.4)

The emotion motion presets now drive deterministic, frame-based secondary animation in the reusable character actor: low-amplitude body movement, gentle breathing, subtle head tilt, tiny arm movement, and occasional blinking. Each character ID receives a stable phase offset so multiple actors do not blink or move in lockstep. Motion amplitudes are deliberately bounded to avoid distracting motion or undermining the scene's emotional tone.

The motion calculation is a pure function with no timers, randomness, browser APIs, or runtime state. It can therefore render reproducibly in Remotion and is covered by regression tests for every supported preset, numeric bounds, deterministic output, actor phase offsets, and safe fallback behavior. This remains a stylized illustration layer; it does not infer additional emotion beyond the storyboard annotation.

Run the complete P0.4 motion and storyboard tests with:

```bash
npm run remotion:test:storyboard
```
