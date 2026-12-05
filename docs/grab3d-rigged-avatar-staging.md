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

## Desktop walk-cycle proof of concept

The office preview now attempts to load the CC0 Business Woman rigged asset on desktop only and uses its published Walk clip for one designated staff avatar. That avatar follows a short, reversible corridor path from the research suite toward the production suite. This is a staging proof of the rigged skeleton, animation mixer, and in-place locomotion; it is not yet a general employee navigation system.

The proof is skipped when the browser requests reduced motion and is never loaded on mobile. Android continues using the lighter static GLB variants. If the rigged download or Walk clip fails, the already-loaded static avatars remain visible. The route and visual fit still require browser QA before expanding to other staff or rooms.