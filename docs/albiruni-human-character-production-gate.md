# Albiruni Human Character Production Gate

Status: specification and review gate only. This document does not claim that production-quality character assets or deformation-tested rigs are present.

## Objective

Replace the current procedural placeholder characters with a newly authored, human-proportioned 3D character family. The two legacy GLB files in `public/assets/avatars/grab3d/` are reference uploads only; they are not the approved final character set and must not be silently selected as the new default.

The target is a polished, semi-photorealistic real-time human appearance that remains readable at office-camera distance and performs on desktop and mid-range Android devices.

## Required source deliverables

Each approved character package must include:

- Editable Blender source file (`.blend`) with a clean, named armature and organized collections.
- Exported GLB with embedded textures and animation clips.
- A preview sheet showing front, back, left, right, three-quarter, seated-at-desk, and walking poses.
- Asset manifest recording creator, source/provenance, license, Blender version, export settings, dimensions, triangle count, texture sizes, skeleton/clip names, and SHA-256.
- Attribution and license text stored beside the asset. Commercial use, modification, and web redistribution must be explicitly permitted.

No asset may be accepted from an unclear source or with a license that prohibits redistribution.

## Character construction and rig

- Use a coherent deforming body mesh or deliberately separated rigid accessories; do not present disconnected primitive parts as a finished human.
- Use a humanoid armature with documented pelvis/hips, spine, chest, neck, head, bilateral clavicle, upper/lower arm, hand, upper/lower leg, and foot bones. Finger bones are strongly preferred for close-up interactions.
- Mesh deformation must be driven by vertex groups and an armature modifier. Accessories may be rigidly parented only where anatomically appropriate.
- Every deforming vertex must have valid, normalized weights. No vertex may reference a missing bone; no unexplained zero-weight islands are allowed.
- Test shoulder, elbow, wrist, hip, knee, and ankle deformation at representative extremes. A valid GLB skin structure alone is not proof of good deformation.
- Keep the rest pose, forward axis, unit scale, and ground plane documented and consistent across the character family.

## Required animation clips

Clip names are case-sensitive and must be recorded in the manifest:

| Clip | Required review |
| --- | --- |
| `Idle` | Natural breathing and subtle posture variation; no visible foot sliding |
| `Walk` | Alternating gait, believable weight transfer, feet contact the floor |
| `Sit` | Controlled transition into a chair with hips aligned to the seat |
| `Typing` | Seated posture, hands reach keyboard, elbows and shoulders remain plausible |
| `Talk` | Restrained head, hand, and upper-body motion suitable for meetings |

Clips must be loopable where appropriate, use a consistent skeleton, and avoid root-motion drift unless the runtime explicitly consumes root motion. The runtime must not play a walking cycle while the character is stationary at a workstation.

## Foot contact and office placement

Review the character in the actual Albiruni office scene, not only in an isolated animation viewer:

1. Shoes rest on the floor plane in standing and walking poses.
2. During planted phases of the walk cycle, the stance foot remains visually fixed relative to the floor.
3. Seated characters have pelvis, thighs, knees, and feet aligned plausibly with the chair, desk, and floor.
4. Hands reach the keyboard or desk surface without passing through the monitor or tabletop.
5. Character scale is consistent across floors and with desk/chair dimensions.
6. Animation transitions do not snap, float, penetrate furniture, or leave a character walking in place indefinitely.

Foot locking and furniture contact require visual review and, ideally, animation/scene tests. They are not certified by checking GLB metadata alone.

## Materials and appearance

- Use PBR materials with believable skin response, restrained roughness/metalness, and physically plausible fabric/hair response.
- Avoid plastic-looking skin, oversaturated clothing, flat unlit faces, and obvious primitive geometry.
- Provide varied but coherent Indonesian office attire and distinct hairstyles/appearance without relying on caricature.
- Preserve employee identity mapping from the dashboard. Do not invent replacement employee identities when the existing roster is available.
- Ensure facial features and clothing remain legible at the normal office camera distance.

## Performance budgets

These are acceptance targets, not current measurements:

| Metric | Mobile target | Desktop target |
| --- | ---: | ---: |
| Character GLB | 1–3 MB | 3–8 MB |
| Texture resolution | up to 1K | up to 2K |
| Character triangles | target 15k–35k | target 25k–60k |
| Materials per character | 4 or fewer where practical | 4 or fewer where practical |
| Animation | shared clips/skeleton where possible | shared clips/skeleton where possible |

Use LODs, shared materials, texture compression where supported, frustum/visibility-aware mixer updates, and staged loading. Do not load twelve unique high-detail characters at full resolution on mobile without measured evidence that the device budget allows it.

## Validation gates

### Gate A — file and structural validation

Run `scripts/validate_albiruni_character_glb.py` against each candidate. It checks GLB structure, skin references, joint/weight accessor contracts, embedded textures, and required animation profiles.

A passing result means only that the file meets those structural checks. It does not prove visual realism, useful weight distribution, clean deformation, foot contact, or animation quality.

### Gate B — Blender review

Open the source file and inspect:

- Rest pose and bone naming.
- Weight-paint visualization and normalized weights.
- Shoulder/elbow/hip/knee/ankle deformation at extreme poses.
- Walk contact frames and planted-foot drift.
- Seated and typing poses against representative office furniture.
- Material appearance under neutral and office lighting.

Record reviewer, Blender version, issues, and pass/fail evidence.

### Gate C — browser and device review

- Test the GLB in the same Three.js revision used by the app.
- Confirm all clips load and transition without console errors.
- Capture desktop and Android-sized WebGL screenshots.
- Check draw calls, memory, loading time, and frame pacing with the full office scene.
- Perform a physical Android smoke test before enabling the asset for all employees.

## Rollout policy

1. Approve one male-presenting and one female-presenting sample character with complete source, attribution, and license.
2. Pass Gates A, B, and C before enabling either asset by default.
3. Integrate behind a feature flag with a reliable procedural fallback for load failures.
4. Verify employee identity-to-character assignment and seated/standing role poses.
5. Expand the approved family only after performance and visual acceptance.

Until all gates pass, keep the existing procedural renderer as a clearly temporary fallback. Do not describe the result as photorealistic or production-ready, and do not merge or deploy this work without explicit approval.


## Current Blender rig prototype

A reproducible articulated blockout generator is available at
`scripts/blender/create_albiruni_rigged_blockout.py`.

Run it from the repository root with Blender 3.6 or newer:

```bash
blender --background --python scripts/blender/create_albiruni_rigged_blockout.py
```

The script creates a named humanoid armature, a joined character blockout mesh,
per-segment vertex groups, an armature modifier, and a short keyed elbow smoke
test. Its weights are intentionally rigid (one bone per body segment). This
proves only that the Blender rig-to-mesh plumbing can be generated
reproducibly; it is **not** the required smooth, connected production skin.
The output must not be exported to the live office or described as realistic.

Next Blender work must replace the rigid segment weighting with normalized
multi-bone weights on a continuous deforming body surface, then add hand/finger
detail, facial topology, clothing layers, and the required animation clips.
Review the shoulder, elbow, hip, knee, and ankle at extreme poses before the
asset can pass Gate B.
