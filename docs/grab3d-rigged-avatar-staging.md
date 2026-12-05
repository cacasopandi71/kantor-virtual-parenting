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
