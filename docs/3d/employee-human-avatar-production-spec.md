# Albiruni Studio — Human Avatar Production Specification

Status: visual reference approved; production meshes are not yet present.

## Visual source of truth

The two user-provided reference sheets define the new employee appearance direction:

- Female employee: realistic adult Indonesian office professional wearing a taupe/beige hijab, warm ivory long-sleeve blouse, charcoal tailored trousers, dark belt and black office shoes. Blue lanyard with employee ID.
- Male employee: realistic adult Indonesian office professional with short neat black hair, muted sage-green button-up shirt with sleeves rolled to the forearm, charcoal tailored trousers, dark belt and black office shoes. Blue lanyard with employee ID.
- Both sheets show front, right profile, left profile, back and walking views.
- Target is realistic human proportions and physically based materials, not cartoon, low-poly, primitive geometry, or a recolor of legacy GLB files.

The sheets are visual references, not production 3D assets. Do not treat a flat image as a rigged character or ship it as an avatar mesh.

## Character asset deliverables

Each approved character must be delivered as a newly authored, independently editable 3D asset:

1. Clean, manifold character mesh with human proportions and separate clothing/accessory material regions.
2. UVs and PBR textures (base color, roughness, normal where useful); realistic skin, cloth, leather and footwear response.
3. A humanoid skeleton with consistent bone naming/orientation across the roster.
4. Skin weights tested for shoulders, elbows, wrists, hips, knees, ankles, hijab folds and seated poses.
5. Facial geometry and expression support appropriate to the chosen runtime budget.
6. Exported GLB with embedded textures, optimized geometry and no external runtime dependencies.

## Required animation clips

Use explicit authored clips; do not label a static pose as an animation.

- `Idle_Standing`: subtle breathing and balanced posture.
- `Walk`: complete gait cycle with alternating legs, arm counter-swing and foot contact; no skating or floating.
- `Sit` / `Idle_Seated`: stable seated pose with feet grounded.
- `Typing`: seated upper-body and hand motion aligned to a desk-height keyboard.
- `Review`: restrained reading/review gesture.
- `Talk`: natural conversational hand and head movement.

The runtime must verify that a requested clip exists and fall back safely when it does not. Never synthesize a walk by moving the whole character across the floor without a gait cycle.

## Runtime and performance gates

- Keep a shared skeleton contract and per-character appearance variation.
- Prefer mesh/texture reuse only within the same character asset; do not reuse the old two GLBs as the source of the new roster.
- Validate GLB parseability, mesh count, vertex/index counts, material and texture budgets, skeleton presence, skin weights, animation names and duration.
- Initial budget target: warn above 12 MiB per character and reject above 24 MiB unless a documented exception is reviewed.
- Test Android/mobile and desktop; use adaptive pixel ratio, lazy asset loading and bounded texture resolution.
- If an asset fails validation or loading, show a deliberate neutral fallback and a diagnostic; never silently report the new human asset as loaded.

## Roster integration and privacy

- The canonical employee identity roster remains the source of role IDs and public display labels.
- CEO identity remains Caca Sopandi.
- Employee profile data and personal attributes must remain in the authenticated CEO surface. The public office endpoint may expose only aggregate-safe operational states.
- Do not infer gender, ethnicity or other personal attributes from a name. A character appearance assignment must come from an explicit, reviewed profile field or an approved neutral role assignment.

## Acceptance criteria

A character is ready only when its new GLB passes structural and visual validation, all required animation clips are verified, walking shows planted foot contact, seated typing aligns with the workstation, and the asset passes the mobile performance budget. Until then, mark its roster entry as pending rather than presenting primitive geometry as the final human model.
