# Albiruni Studio — New Human Character Production Specification v1

## Purpose

Create a new, independently authored male and female 3D employee character set from the approved turnaround reference. The existing `public/assets/avatars/grab3d/*.glb` files are legacy inputs and MUST NOT be used as source meshes, retargeting bases, or runtime fallbacks for this character set.

This document is a production contract, not a claim that finished meshes have already been created.

## Approved visual direction

- Two baseline characters: male and female office employees.
- Preserve the approved reference's five-view identity: front, right profile, left profile, back, and a natural walking pose.
- Male baseline: light-blue rolled-sleeve office shirt, dark charcoal trousers, belt, dark dress shoes, wristwatch, employee ID lanyard.
- Female baseline: cream rolled-sleeve blouse, dark trousers, professional shoes, wrist accessory, employee ID lanyard.
- Human proportions, believable facial anatomy, natural hands, realistic cloth folds, coherent hair volume, PBR shading and studio-quality material response.
- Keep face, hair, body proportions, outfit and accessories consistent across all views and animation states.
- The turnaround image is a visual reference only; it is not geometry and must not be presented as a production-ready 3D asset.

## Required source project and exports

For each character, deliver:
- Editable Blender `.blend` source.
- Optimized GLB runtime export.
- Humanoid armature with documented bone naming/orientation and a neutral rest pose.
- Embedded PBR textures; no external texture paths.
- Attribution and license record for every external base, texture, hair, garment, or rig component.
- Preview renders: front, both profiles, back, and walk-cycle contact poses.

The character geometry must be newly authored/customized for Albiruni Studio. A third-party base may be used only after license and provenance review; do not import the two legacy GLBs.

## Minimum animation clips

Use consistent, descriptive clip names:
- `Idle`
- `Walk`
- `Sit`
- `Type`
- `StandToSit`
- `SitToStand`

Walk acceptance: alternating foot contact, planted stance foot, no visible foot sliding/floating, plausible pelvis and arm counter-swing. Typing acceptance: seated pelvis and feet remain grounded, forearms reach keyboard height, subtle head/upper-body motion. Idle must not drift or slide.

## Runtime and performance budgets

These are acceptance targets, not current measured results:
- Mobile GLB: target 1–3 MB per character; desktop GLB: target 3–8 MB.
- Mobile textures target 1K; desktop textures target 2K maximum unless justified.
- Use mesh compression and texture compression where supported by the current runtime.
- Keep material slots and draw calls low; provide mobile LOD.
- Load only visible/assigned characters; avoid eagerly loading all staff models on mobile.
- Preserve the existing procedural avatar fallback until a new asset passes all acceptance checks.

## Validation gates

Reject an asset if any of the following is true:
1. Source/license/attribution is missing or redistribution is not explicitly permitted.
2. Humanoid armature is absent, disconnected, or incorrectly oriented.
3. Required animation clips are absent or have incorrect names.
4. Feet do not align to the ground plane in rest and walk poses.
5. Textures are missing, external, or exceed the approved budget without documented exception.
6. GLB fails structural validation or renders incorrectly in the target Three.js runtime.
7. Character appearance materially differs between the five reference views.

## Safe implementation sequence

1. Produce and review the male and female source meshes and Blender projects.
2. Rig both characters and author the six animation clips.
3. Export GLB and run structural, animation, texture, size, and ground-contact validation.
4. Integrate behind a feature flag with a procedural fallback.
5. Validate desktop and Android viewports, including frame time, memory, loading behavior, and animation transitions.
6. Only then expand to role-specific employee variants.

## Current status

- Approved 3D turnaround reference: available in the conversation.
- Production specification: established by this document.
- New Blender source meshes, rigged GLBs, and animation clips: NOT YET CREATED.
- Runtime integration and deployment: NOT INCLUDED in this change.
