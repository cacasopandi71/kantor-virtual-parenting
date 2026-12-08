# Modern Cartoon 3D Office Redesign

## Visual direction
The shared public and CEO views now use a purpose-built animated-film-inspired architectural cutaway rather than the previous single-level blockout.

- Three fully assigned interior levels plus an open-air rooftop garden and pool.
- A readable isometric cutaway with the camera-facing façade open, glazed partitions, room signage, daylight windows and warm material palette.
- The roof deck is translucent rather than an opaque cap, so the default camera can show the rooftop and the occupied floors below in one view; the initial camera is framed to reveal the building instead of looking straight down onto the roof.
- Portrait mobile view uses a wider field of view and a front-facing overview to keep the building within the narrow screen; desktop keeps the isometric overview.
- Lighting uses restrained cinematic exposure, longer atmospheric depth and softer fill so pastel materials retain clearer contrast on desktop and Android.
- Ground floor: reception and guest lounge, a 13-seat boardroom, musholla, adjacent wudhu area, toilets, server room, café/pantry, lift and open stair core.
- Department floor: separate Riset & Pengembangan, Studio Produksi and Quality Control suites.
- Leadership floor: separate CEO office, coordination, archive and analytics areas.
- Toilets are represented on every occupied floor. The lift shaft and stairwell remain vertically aligned.
- The musholla has a direct adjacent wudhu entrance; trees and landscape props remain outside the prayer hall.
- The rooftop is intentionally uncovered and includes a pool, planters, flowers and lounge seating.
- Twelve workstations are assigned across department and leadership floors. Staff avatars are placed at the chair side of each desk; the manager and CEO are standing while the remaining team use seated working poses.
- Workstations now include keyboard keys, mouse pads, documents, pen holders, desk plants, monitor stands, drawer details and chair bases. Chair-side positions and monitor coordinates rotate with the desk orientation so seated staff face their screens on every floor.
- The meeting room is sized and furnished for all twelve staff plus the CEO.
- The same modern-office-layout.js module is used by the public office and authenticated CEO dashboard.

## Character and animation direction
- Rounded animated-feature proportions, layered hair, expressive facial features and soft skin/material response.
- Five lightweight hairstyle silhouettes and varied skin/hair palettes distinguish the public team members; seated staff keep their forearms angled toward keyboards when activity telemetry is unavailable.
- Articulated upper and lower arms and legs; seated poses retain bent legs while activity animation moves arms naturally.
- Workstation placement and character floor height share one coordinate contract so employees do not appear on a different storey from their desks.
- Public role labels remain anonymous; the CEO dashboard retains its existing authenticated-only employee details and approval controls.

## Performance and safety
- Uses the repository's pinned Three.js runtime; no external 3D model downloads are added.
- Existing mobile pixel-ratio cap, reduced-motion behavior, hidden-tab render pause and public telemetry privacy boundary remain.
- Existing workflow, YouTube publishing, Drive handoff, QA thresholds and CEO approval behavior are not changed by this visual redesign.

## Acceptance checks
1. Both office views import the same versioned layout module.
2. All twelve workstations expose floor-aware coordinates and monitor references.
3. Three interior floors, open rooftop, room allocation, lift, stairwell, wudhu and bathrooms are present.
4. Employee positions sit behind their assigned desks and preserve the floor elevation.
5. Desktop and mobile Chromium/WebGL rendering must pass before the change is considered ready for review.
