# Grab3D Avatar Integration

## Imported assets

The renderer reuses the two downloaded GLB prototypes across all 12 staff positions using SkeletonUtils clones; geometry and materials remain shared where supported by the clone operation. Desktop uses the full-quality pair, while mobile uses the Light pair. The two rigged desktop walkers remain an additional staged behavior for their assigned positions. Profile frame time and memory on representative Android devices before increasing scene complexity further.

The office renderer now loads two GLB assets from same-origin public paths:

- `/assets/avatars/grab3d/business-woman.glb`
- `/assets/avatars/grab3d/man-in-t-shirt.glb`

The current GitHub objects were checked on 2026-12-05:
- `business-woman.glb`: 17,535,348 bytes
- `man-in-t-shirt.glb`: 16,745,328 bytes

The integration uses the repository's Three.js r128 runtime with the matching r128 GLTFLoader and SkeletonUtils examples modules. The renderer loads each source model once, clones the skinned scene for each staff position, normalizes each clone to a 3-unit height, enables mesh shadows, and uses named idle/work clips only when present.

## Runtime fallback and performance

Procedural avatars remain visible until both source GLBs have loaded and each clone has been prepared. If loading fails, the procedural staff remain in place. The two source GLBs are fetched once per page load and cloned in memory; this avoids twelve independent downloads.

The desktop renderer continues to use the original full-quality source GLBs (approximately 16–17 MiB each). Android/mobile now loads the publisher's official light variants (1K textures): business-woman-light.glb is 6,207,536 bytes and man-in-t-shirt-light.glb is 5,957,032 bytes. Their combined size is 12,164,568 bytes (about 11.6 MiB), versus 34,280,676 bytes (about 32.7 MiB) for the original files: approximately 64.5% less model data. Both light GLBs, their publisher-supplied LICENSE.txt files, manifests, and an import report are committed. The branch-scoped GitHub Actions workflow validates CC0-1.0, the official light variant, file size, and GLB magic bytes before committing. The light variants are static like the original uploaded files; they do not add skeletal animation. Desktop full-quality files remain unchanged.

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
