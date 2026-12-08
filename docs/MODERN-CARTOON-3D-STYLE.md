# Modern Cartoon 3D Office Style

## Visual direction

The office uses a modern animated-film-inspired 3D style rather than low-poly geometry or photorealistic scans:

- Friendly, visibly enlarged rounded heads, fuller cheeks, expressive eyes and layered hair on procedural role avatars.
- Softly rounded torso and facial silhouettes while retaining the existing articulated arms and forearms.
- A brighter, gently saturated palette and matte, tactile finish for opaque architectural materials.
- Existing transparent glass, wood textures, emissive displays, room layout, role mapping, and camera controls remain intact.
- The same shared renderer is used by the public office and CEO dashboard so the visual language stays consistent.
- Both pages use a versioned renderer import so browser caches cannot silently retain an older shared engine after a visual update.

## Runtime and performance

- The procedural avatar remains the always-available fallback.
- No external model URL or additional Three.js copy is introduced.
- Existing repository-hosted GLB files are not automatically loaded for all employees; their file sizes and mobile memory costs require a separate asset optimization and licensing review.
- Existing reduced-motion handling, visibility-aware render loop, and mobile pixel-ratio caps remain unchanged.

## Acceptance checks

1. Shared engine applies the finish only to opaque, untextured materials; glass and mapped surfaces are preserved.
2. Employee heads and eyes are subtly enlarged without changing role-to-desk placement or avatar animation API.
3. Existing WebGL browser tests pass on desktop and common mobile viewport sizes.
4. Public and CEO pages continue to use the same shared engine.
5. Room geometry, departments, room labels, and operational data contracts are unchanged.
