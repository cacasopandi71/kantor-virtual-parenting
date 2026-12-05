# Grab3D Avatar Integration

## Imported assets

The office renderer now loads two GLB assets from same-origin public paths:

- `/assets/avatars/grab3d/business-woman.glb`
- `/assets/avatars/grab3d/man-in-t-shirt.glb`

The current GitHub objects were checked on 2026-12-05:
- `business-woman.glb`: 17,535,348 bytes
- `man-in-t-shirt.glb`: 16,745,328 bytes

The integration uses the repository's Three.js r128 runtime with the matching r128 GLTFLoader and SkeletonUtils examples modules. The renderer loads each source model once, clones the skinned scene for each staff position, normalizes each clone to a 3-unit height, enables mesh shadows, and uses named idle/work clips only when present.

## Runtime fallback and performance

Procedural avatars remain visible until both source GLBs have loaded and each clone has been prepared. If loading fails, the procedural staff remain in place. The two source GLBs are fetched once per page load and cloned in memory; this avoids twelve independent downloads.

The source GLBs are approximately 16–17 MiB each. This is acceptable for an initial integration test but is larger than the preferred mobile target. A later optimization pass should create a mobile-optimized derivative (ideally 1–3 MiB) and desktop derivative (ideally 3–8 MiB), preserving the rig and animation clips. Do not replace source files until the optimized versions pass visual and skeleton validation.

## Licensing record

The official Grab3D model pages were checked on 2026-12-05:

- Business Woman: https://grab3d.com/models/characters/business-woman/
- Man in T-Shirt and Jeans: https://grab3d.com/models/characters/man-in-t-shirt/

Both pages explicitly state CC0 1.0 / public domain and permit personal and commercial use without attribution. Grab3D's developer documentation also describes its published model API and assets as CC0 content.

The two files currently committed by the repository owner are approximately 17.5 MB and 16.7 MB, matching the pages' full-quality GLB sizes (17 MB and 16 MB), not the separately listed rigged GLBs (13 MB each). Treat the current files as static high-detail variants unless binary inspection proves otherwise. The official pages say the rigged variants are separate files and provide walk/run clips.

No fabricated `LICENSE.txt` or `manifest.json` is included. The model-page links and license terms above are the source record. Do not describe the current uploaded variants as animated or rigged until verified.

## Validation

Run:

```bash
python -m unittest tests/test_grab3d_avatar_integration.py
```

This checks file presence, GLB magic bytes, the 20 MiB import limit, script loading order, loader exports, same-origin asset paths, and the procedural fallback. It does not replace browser-based visual QA or independent license verification.
