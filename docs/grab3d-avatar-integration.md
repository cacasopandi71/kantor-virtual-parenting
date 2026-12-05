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

## Licensing gate

The binary files were manually uploaded by the repository owner. Their presence in the repository does not independently prove redistribution rights. The exact model-page license and permitted commercial/web redistribution terms must be confirmed and recorded before merging this integration into production.

No fabricated `LICENSE.txt` or `manifest.json` is included. Once the source-page license is verified, add an asset attribution record with the source URL, model title, license identifier, verification date, and any required attribution. If the license is not CC0 or does not permit public web redistribution, do not publish the asset.

## Validation

Run:

```bash
python -m unittest tests/test_grab3d_avatar_integration.py
```

This checks file presence, GLB magic bytes, the 20 MiB import limit, script loading order, loader exports, same-origin asset paths, and the procedural fallback. It does not replace browser-based visual QA or independent license verification.
