# Office Work Animation Research

## Goal

Add credible seated-office behavior to the existing Grab3D staff without replacing the current working locomotion demo or increasing Android downloads before profiling.

## Candidate animation source

Quaternius Universal Animation Library:
- Official pack: https://quaternius.com/packs/universalanimationlibrary.html
- Distribution: https://quaternius.itch.io/universal-animation-library
- License stated by publisher: CC0 1.0.
- Publisher describes 120+ humanoid animations, including sitting, and compatibility with common humanoid rigs such as Mixamo.
- The free Standard package is a subset; the publisher's distribution page lists the Standard ZIP separately from Pro and Source.

KinemIQ catalog entries sourced from Quaternius' Universal Animation Library:
- Sitting idle: https://kinemiq.app/animations/idle-sitting/
- Sitting and talking: https://kinemiq.app/animations/idle-sitting-and-talking/
- These entries describe CC0 1.0 clips exportable as FBX, GLB/glTF or BVH, and support applying the clip to an uploaded rig in its browser studio.

## Compatibility gate — not yet passed

The current Grab3D rigged characters are already used for Walk/Run corridor demonstrations. The repository records 24 bones for the Grab3D rig. Quaternius describes a universal humanoid rig and Mixamo retarget compatibility, but this does not prove exact bone mapping, rest-pose alignment, scale, or hand-to-desk contact for these specific Grab3D files.

Before runtime integration:
1. Obtain the official CC0 animation package and retain its license file and source/version record.
2. Retarget one sitting-idle and one sitting-talk clip onto a copy of each Grab3D rig.
3. Inspect shoulder/elbow/wrist/hip/knee alignment, root motion, foot contact, and seated height in Blender or an equivalent validator.
4. Confirm the animation clip names and GLB export with Three.js r128 GLTFLoader.
5. Run a browser preview on desktop and Android; measure download bytes, frame time, and memory.
6. Keep the existing Walk/Run state machine and procedural fallback unchanged until these checks pass.

## Activity scope

- Sitting idle and sitting/talking are candidate states, subject to successful retargeting.
- The current sources do not establish a suitable keyboard-typing clip. Do not label a generic sitting or talking clip as typing.
- Typing should be added only after a dedicated CC0 clip is found or a new animation is authored and reviewed, with keyboard/desk contact checked visually.
- Facial expressions, blinking, lip-sync, and finger articulation are not implied by the available Grab3D rig metadata.

## Runtime and release constraints

- Do not load additional animation assets on Android until measured performance supports it.
- Prefer bundling validated clips into the rigged GLB or lazy-loading only when the relevant character/activity is visible.
- Preserve reduced-motion behavior and procedural/static fallbacks.
- Keep this work in the PR branch. Do not merge to main or deploy to the production Vercel site as part of this research step.

## Validation record

Research recorded 2026-12-05. Publisher license and format claims are documented above; actual retarget compatibility with the repository's Grab3D assets remains unverified.


## Implemented interim seated-work controller

A code-authored lightweight seated pose controller now exists in `public/js/employee-work-animation.js` and is initialized for all 12 employee positions from `public/office.html`.

- The procedural staff rig replaces its straight standing leg primitives with bent thigh/shin/foot geometry aligned to the workstation chair.
- Shoulder and forearm pivots receive small asynchronous movement to suggest keyboard work; torso sway is subtle and phase-offset per employee.
- The controller is updated from the existing render loop and adds no external animation downloads.
- Static Grab3D GLBs are hidden for seated workers because a static mesh cannot bend at the hip, knee, elbow or wrist. The procedural articulated work rig is shown for those positions instead.
- The two desktop corridor walkers retain their rigged Grab3D Walk clips and switch back to the GLB model while walking.
- This is an interim procedural animation, not a true retargeted mocap clip. It does not yet provide articulated fingers, convincing hand-key contact, facial animation, or photoreal seated body deformation. Visual review and Android profiling remain required.

Tests in `tests/test_employee_work_animation.py` cover controller installation, all-staff initialization, and the separation between seated procedural rigs and rigged GLB walkers.
