# Remotion Scene Engine (P0)

This is an isolated, data-driven visual engine. It is not connected to the production orchestrator.

## Input contract

Use `sample-storyboard.json` as the v1 example and `storyboard.schema.json` as the formal JSON Schema. A storyboard declares output format, 30 FPS scene durations, layout, animation, optional transitions, optional camera movement, characters, parenting action, and caption.

## Registries

- `CharacterRegistry`: reusable child, parent, and teacher actor components.
- `AnimationRegistry`: frame-based entrance, float, emphasis, and still motion.
- `TransitionProfiles`: deterministic scene entrance transitions.
- `CameraProfiles`: deterministic scene-local push, pull, and horizontal pan, applied to the stage only.
- `LayoutEngine`: safe areas and stage/caption geometry for both formats.
- `ParentingVisuals`: initial parenting action illustrations.

## Validation

Run:

```bash
npm run remotion:validate:storyboard
npm run remotion:test:storyboard
npx remotion compositions remotion/index.ts
```

The workflow renders a short synthetic visual smoke-test MP4 and checks its frame dimensions, rate, count, and duration. This is an isolated test artifact, not a production video.

## Current limitations

P0 is not connected to the production orchestrator and does not yet provide production audio/subtitle integration, visual semantic QC, or production renderer integration. The existing FFmpeg production path remains unchanged. The semantic generator remains deterministic and rule-based; generated choices still need review.

## P0.2 — semantic storyboard

The deterministic Indonesian-language generator converts parenting scripts into storyboard scenes. It maps semantic cues to parenting actions, poses, layouts, and animation presets, and emits a separate decision report with source-sentence traceability. It also classifies context, emotion, causal/contrast/sequence relations, and parenting strategies. It does not call paid APIs or external models.

## P0.3 — emotion-to-performance

Each generated scene may carry a detected emotion. Emotion profiles map it to reusable facial expressions, body language, and subtle motion. Parent actors use supportive responses when a child is sad, frustrated, or anxious. This stylized vector baseline is not a diagnosis of a real child's emotional state.

## P0.4 — character micro-motion

Character actors use deterministic, bounded frame-based breathing, head tilt, body movement, arm movement, and blinking. Stable character IDs provide phase offsets so actors do not move in lockstep.

## P0.5 — scene transitions

Each scene may declare an optional transition: `cut`, `fade`, `slide-left`, `slide-right`, or `zoom`. Duration is 1–30 frames and shorter than the scene. Transitions apply only on scene entrance. The non-overlapping Sequence timeline and total frame count remain unchanged.

## P0.6 — camera choreography

Each scene may declare an optional camera object, for example:

```json
{ "camera": { "type": "push-in", "intensity": 0.65 } }
```

Supported camera presets are `static`, `push-in`, `pull-out`, `pan-left`, and `pan-right`. Intensity is bounded from 0 to 1; omitted camera settings preserve the static legacy framing. Motion uses a deterministic smoothstep curve over the scene's local frame range. Camera transforms are applied only inside the clipped stage viewport, so the title and captions remain stationary and legible. Camera movement does not change scene duration, transition timing, character positions, or output dimensions. The deliberately restrained presets avoid aggressive camera motion in parenting/education content.

Run `npm run remotion:validate:storyboard` and `npm run remotion:test:storyboard` to validate the sample and run the pure-function regression suite.

## P0.7 — visual focus and depth layers

A scene may optionally declare a visual focus:

```json
{ "focus": { "target": "child", "intensity": 0.6 } }
```

Supported focus targets are `balanced`, `action`, `child`, `parent`, and `teacher`. The selected target receives a restrained scale/brightness emphasis; other visual entities remain visible with only subtle attenuation. Omitted focus settings default to `balanced` and preserve the previous scene appearance.

Each character may optionally declare `depth`: `background`, `midground`, or `foreground`. This controls stacking and restrained visual separation. Omitted depth defaults to `midground`. Focus and depth are presentation-only and do not affect scene timing, transitions, camera motion, character coordinates, or output dimensions. The title and caption remain outside the focus/depth stage.

## P0.8 — ambient atmosphere and environmental motion

A scene may optionally declare an atmosphere profile:

```json
{ "atmosphere": { "preset": "supportive", "intensity": 0.45 } }
```

Supported presets are `neutral`, `warm`, `calm`, `playful`, `focused`, and `supportive`. Intensity is bounded from 0 to 1 and defaults to a restrained 0.5 when a preset is supplied. If the entire atmosphere property is omitted, its intensity is zero so existing v1 storyboards retain their previous appearance. A deterministic low-amplitude pulse modulates the soft radial ambient gradients. The atmosphere is a decorative background layer behind the action illustration and characters; it does not affect caption/title layers, scene timing, transitions, camera motion, character focus, or depth ordering.

## P0.9 — semantic props and interaction engine

Scenes may optionally declare semantic props and explicit actor-to-target interactions. Both properties are additive to storyboard v1; scenes without them render as before.

Example:

```json
{
  "props": [
    { "id": "blue-shirt", "kind": "shirt", "x": 58, "y": 55, "scale": 0.78, "color": "#A8C8D8" }
  ],
  "interactions": [
    { "id": "child-selects-shirt", "kind": "reach", "actorId": "child-main", "targetType": "prop", "targetId": "blue-shirt", "progress": 0.8 }
  ]
}
```

Supported prop kinds: `shirt`, `pants`, `hanger`, `clothing-rack`, `basket`, `book`, and `toy`. Supported interactions: `reach`, `hold`, `point`, `assist`, and `place`; targets may be a prop or another character. IDs are unique within their collection, actor and target references are checked by the storyboard validator, and progress is bounded to 0–1.

`PropRegistry` renders deterministic, frame-aware vector props. `InteractionEngine` resolves actor/target coordinates and renders a subtle animated relationship cue; the actor's reaching arm is selected from the declared interaction. Props use the same stage coordinate space and depth layers as characters. All features are optional and do not alter timing, camera, transitions, captions, or legacy storyboards.


## P0.9.1 — semantic action mapping and choreography

When a scene omits `props` and/or `interactions`, `semantic_choreography.mjs` derives suitable visual objects and actor-target gestures from the existing `action.kind`. It covers choosing clothes, dressing practice, observing a child, offering help, celebrating, and parent-child conversation. The mapping is deterministic and uses only characters already declared in the scene. Explicit props and interactions remain authoritative; partial overrides are supported. Multi-step interactions are staged in ordered, smooth progress windows across the scene duration. This is a rendering-time default: storyboard version 1 and its JSON Schema remain unchanged, and scenes without P0.9 data continue to validate.

Run `npm run remotion:test:storyboard` for semantic mapping and choreography regression tests. The scene-engine CI also renders the 600-frame synthetic storyboard and inspects representative frames, including scenes where props/interactions are inferred automatically.


## P0.9.2 — context-aware semantic mapping

The render-time mapper reads the scene caption and action label, not only the broad `action.kind`. It classifies Indonesian parenting context (self-care, learning, play, emotion regulation, social, and transitions), scoped negation, conditional help, causal/effect, contrast, and sequence cues. Negative instructions such as “jangan langsung membantu” are translated into an observation/waiting alternative rather than an assist gesture. Object selection follows the sentence topic (for example, books for learning and toys for play), while explicit storyboard props/interactions remain authoritative. The renderer supplies the preceding caption so sequence/effect relations can be traced across scene boundaries. This remains a deterministic, rule-based baseline: ambiguous or conflicting language should be reviewed and is not treated as a full natural-language understanding model.

Regression coverage includes negation scope, conditional help, causal/effect and sequence relations, topic-to-prop selection, legacy v1 fallback, and explicit overrides. The CI visual smoke render uses the sample storyboard's auto-generated second scene to exercise context-aware props and gestures in rendered frames.


## P0.9.3 — object and character interaction choreography

Interactions now drive the character's actual reaching arm, not only a decorative actor-to-target line. A deterministic eased hand path moves from the actor's resting position toward the target, selects the left or right arm from target direction, and exposes contact/transfer/release phases. For `hold` and `place`, the prop attaches to the hand during transfer and follows the same frame-derived coordinates; `place` releases it at a stable landing point. Character and prop positions are calculated from the same interaction progress so their movement remains synchronized. Existing interaction IDs, target references, storyboard v1 schema, and optional interaction fields are unchanged.

Regression tests cover deterministic motion, target resolution, hand approach/contact, object attachment, placement/release, and left/right arm selection. The sample storyboard includes a reach → hold → place sequence so the isolated Remotion smoke render exercises object transfer as well as the legacy v1 rendering path.


## P0.9.4 — two-character handoff choreography

P0.9.4 adds an optional `handoffToId` on an existing v1 `hold` interaction targeting a prop. The original required interaction fields and storyboard version are unchanged. The giver reaches and closes a grip, carries the prop toward the receiver, and the receiver reaches into the same transfer point. Ownership changes at a defined handoff phase; after transfer the prop follows the receiver's hand and the receiver has a small response motion. Both arm paths and prop coordinates are derived from the same interaction progress. Legacy interactions without `handoffToId` retain their prior behavior.

Regression coverage includes recipient resolution, invalid/self recipient rejection, grip closure, receiver reach, transfer continuity, receiver response, and deterministic motion. The sample storyboard now renders a child-to-parent handoff followed by the receiver placing the object; CI samples frames across approach, transfer, receiver grip, and placement.


## P0.9.5 — perspective, depth, and receiver response

Interaction frames now expose a bounded perspective scale derived from hand position in stage depth. The hand/grip illustration scales with that value, carried props use the same scale, and receiver body lean is synchronized to the receiver hand path and handoff response. The receiver switches to a supportive, engaged facial/body response only while the handoff response is active; legacy character and storyboard v1 fields remain unchanged. Props continue to render beneath the character actor layer so the actor hand is drawn over the held object rather than disappearing behind it.

Regression tests cover bounded depth scaling, receiver response synchronization, and reversed-direction/close-spacing handoff geometry. CI samples six frames (65, 75, 85, 95, 105, 125) across approach, grip, receiver reach, transfer, and placement. The smoke check verifies rendered image dimensions, non-empty output, and frame uniqueness; it does not replace a human aesthetic review.

 
### P0.9.6 — Natural interaction continuity
- Uses quintic easing and shallow hand-approach arcs to reduce abrupt velocity changes at gesture boundaries.
- Adds wrist orientation and eased grip/release transitions while preserving existing storyboard v1 fields and interaction semantics.
- Receiver emotional response is a continuous intensity signal that blends body lean, head movement, eye openness, and smile shape rather than switching on as a binary event.
- Regression coverage checks easing endpoints, response ramps, wrist/body bounds, and prop continuity around ownership transfer.
- CI visual smoke samples eight frames across approach, grip, receiver response, handoff, carry, and release.
