# Grab3D Avatar Integration

## Imported assets

The repository retains the two original full-quality Grab3D GLB files and the publisher's two Light variants, along with their import metadata. They are source assets and are not automatically loaded for the seated-work scene.

The current GitHub objects were checked on 2026-12-05:
- business-woman.glb: 17,535,348 bytes
- man-in-t-shirt.glb: 16,745,328 bytes
- business-woman-light.glb: 6,207,536 bytes
- man-in-t-shirt-light.glb: 5,957,032 bytes

The office renderer uses Three.js r128. The two separate rigged Grab3D files remain available for desktop Walk demonstrations. Their clips are not used on Android.

## Runtime strategy for seated work

The static full-quality and Light GLBs do not provide a validated seated/typing rig. Loading them and then hiding them behind a procedural seated avatar would waste mobile bandwidth and GPU memory. The current implementation therefore:

- Uses the lightweight articulated procedural seated-work rig for all 12 staff positions.
- Builds bent thighs, shins and feet aligned with the workstation chairs.
- Animates shoulders and forearms with small phase offsets to suggest typing.
- Skips all employee GLB downloads on Android for this scene.
- Loads the two rigged Walk GLBs only on desktop and only when reduced-motion is not enabled; these two employees temporarily use their rigged models while walking.
- Preserves reduced-motion behavior and keeps all work-animation geometry local to the existing Three.js scene.

This prioritizes a visible seated pose and mobile loading performance over showing static standing GLBs that cannot bend their joints. The procedural model is an interim, more stylized representation; it is not equivalent to the original high-detail Grab3D appearance.

## Performance and limitations

No extra animation package is downloaded at runtime. The seated geometry is created once during initialization and updated in the existing animation loop. Android skips the two desktop rigged GLBs entirely.

Typing is currently represented by shoulder/forearm movement. There is not yet exact finger articulation or verified key contact. There are also no authored facial expressions, eye blinks, lip-sync, or complete sit-to-stand transitions. Those require a compatible articulated rig or separately authored animation clips and visual retargeting.

Measure frame time and memory on representative Android devices before production release. Review camera angles, chair alignment, foot contact and keyboard reach in both desktop and mobile previews.

## Licensing record

The official Grab3D model pages were checked on 2026-12-05:

- Business Woman: https://grab3d.com/models/characters/business-woman/
- Man in T-Shirt and Jeans: https://grab3d.com/models/characters/man-in-t-shirt/

Both pages explicitly state CC0 1.0 / public domain and permit personal and commercial use without attribution. Grab3D's developer documentation also describes its published model API and assets as CC0 content.

The two files currently committed by the repository owner are approximately 17.5 MB and 16.7 MB, matching the pages' full-quality GLB sizes (17 MB and 16 MB), not the separately listed rigged GLBs (13 MB each). Treat the current files as static high-detail variants unless binary inspection proves otherwise. The official pages say the rigged variants are separate files and provide walk/run clips.

The publisher-supplied license and manifest files are included for the two Light variants. The original manually uploaded full-quality files do not yet have separate package license/manifest files in the repository; their CC0 status is documented from the official model pages above. Do not describe either set as animated or rigged until verified.

## Validation

Run:

```bash
python -m unittest tests/test_grab3d_avatar_integration.py
```

This checks file presence, GLB magic bytes, the 20 MiB import limit, script loading order, loader exports, same-origin asset paths, and the procedural fallback. It does not replace browser-based visual QA or independent license verification.
