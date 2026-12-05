# Grab3D avatar asset import

The repository imports only two explicitly approved Grab3D models:

- `business-woman`
- `man-in-t-shirt`

Grab3D publishes its library under CC0-1.0. The importer nevertheless checks
that the live model API reports `CC0-1.0` before downloading anything. It also
requires a rigged GLB URL under the model's own `/dl/<slug>/` path, validates
the GLB magic header, applies a 20 MiB per-model cap, and stores the publisher's
license and manifest beside each asset.

## Run the import

1. Open GitHub Actions in this repository.
2. Select **Fetch approved Grab3D avatars**.
3. Choose **Run workflow** on branch `feat/grab3d-avatar-fetch-pipeline`.
4. Review the run log and resulting commit. The workflow pushes imported assets
   only to this development branch.

Expected files:

- `public/assets/avatars/grab3d/business-woman.rigged.glb`
- `public/assets/avatars/grab3d/man-in-t-shirt.rigged.glb`
- Per-model `LICENSE.txt` and `manifest.json`
- `ASSET-IMPORT-REPORT.json`

## Important rollout boundary

This workflow only fetches and records assets. It does **not** activate them in
the 3D office renderer. Before renderer integration, inspect both models in a
browser, verify skeleton and animation clip names, check floor alignment and
scale, and test memory/GPU performance on Android. Keep procedural avatars as
the runtime fallback. No production branch or deployment is changed by this
workflow.
