# Rigged Grab3D Avatar Staging

This is a staging-only asset import. The existing static Full/Light GLBs remain the active runtime assets until the rigged files pass browser visual QA and mobile performance checks.

The fetch workflow reads the official Grab3D model API for the approved slugs, requires the model-level CC0-1.0 license, requires both Walk and Run animation metadata, selects only the rigged GLB, checks the official file size, verifies the GLB binary header, and restricts downloads to Grab3D HTTPS URLs.

Expected staged files:
- `business-woman-rigged.glb`
- `man-in-t-shirt-rigged.glb`
- `RIGGED-ASSET-IMPORT-REPORT.json`

The report records the source URL, byte size, license, declared animation names and `runtime_enabled: false`. No code in `public/office.html` is changed by this workflow.

Why the assets are not enabled automatically:
- Rigged files are separate downloads and may be larger than the mobile Light variants.
- Walk/Run clips are in-place locomotion, not typing, sitting, talking, or facial animation.
- The office has seated/workstation staff; applying a walk cycle indiscriminately would look wrong.
- Mobile must retain the existing Light assets unless measured load time, memory and frame rate justify a change.

After import, inspect both models in the browser, verify their clips and skeleton cloning, then add deliberate animation states only for suitable staff positions. Keep procedural fallback active.

## Desktop multi-staff animation and idle motion

The desktop preview now stages both CC0 rigged staff assets:
- Business Woman follows the corridor between the research and production suites.
- Man in T-Shirt follows a separate corridor path between production and quality control.

Each character uses its own published Walk clip, independent speed, direction and route. If one rigged file fails to load, the other character can still animate and the static GLB fallback remains. Both assets are loaded only on desktop and only when reduced motion is not requested.

Static GLB characters receive restrained breathing/weight-shift motion at the model root. Where a rigged skeleton exposes named head, neck, spine or chest bones, small secondary motion is layered on top. This is deliberately subtle: the supplied static Light/Full assets do not contain authored facial expressions, blinking, lip-sync, typing or seated-work clips.

Android continues to use the lighter static GLBs and procedural fallback, with low-amplitude idle motion rather than downloading the larger rigged files. Keep this mobile trade-off until device-level frame-time and memory measurements justify a richer rig.

This remains a staging animation upgrade, not full AI-driven behavior or pathfinding. Verify both characters' scale, doorway clearance, foot contact, facing direction and frame rate in the Netlify preview before considering a merge.

## Natural locomotion polish

The desktop walk routes now use a small movement state machine rather than an immediate ping-pong reversal:
- Characters ease into the route endpoints, pause briefly, and fade the Walk clip down.
- They turn smoothly while paused, then fade the Walk clip back in before returning along the route.
- During the pause, head and neck bones receive very small look-around motion when those bones exist.
- Each character's pause timing is offset to avoid synchronized, robotic behavior.

This is still corridor locomotion only. The available rigged assets provide Walk/Run clips, not authored sitting, keyboard typing, facial, or conversation clips. Avoid faking those activities with large bone rotations; obtain or author suitable animation clips for those states.
