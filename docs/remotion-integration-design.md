# Remotion Production Integration Design

Status: **DESIGN + ISOLATED ADAPTER PROTOTYPE — NOT IN PRODUCTION**
Branch: `feat/remotion-prototype-phase2`

This document records a safe integration boundary for the isolated Remotion prototype. It does not enable Remotion in production and does not change the existing FFmpeg path.

## 1. Verified current contracts

### Production orchestration

`pipeline/produksi.py::produksi_video(...)` currently:

1. Resolves or downloads one footage clip per script scene.
2. Generates or reuses one narration audio file per scene.
3. Builds scene dictionaries with exactly the media/text fields consumed by the editor:
   - `klip`: local footage path
   - `audio`: local narration path
   - `narasi`: narration text
4. Resolves licensed background music and creates production credits.
5. Calls `pipeline.editor.rakit(adegan, video, workdir, musik=..., font=...)`.
6. Returns the output path, SHA-256, duration, and production metadata.

The orchestration also uses stage callbacks and checkpoint state. A future renderer adapter must not bypass or mutate those responsibilities.

### Existing FFmpeg editor

`pipeline/editor.py::rakit(...)` accepts scene dictionaries containing `klip`, `audio`, and `narasi`. It derives each scene duration from its audio duration plus a 0.35-second pause, builds ASS subtitles from narration, concatenates the footage and narration, optionally mixes licensed background music, normalizes loudness, and emits an MP4.

Its return contract is:
- `durasi`
- `lebar`
- `tinggi`
- `sha256`

### Shared quality gate

`pipeline/qc.py::periksa_video(path, durasi_maks=180)` checks file size, MP4 readability, video and audio streams, 1080×1920 resolution, 30 fps within tolerance, and duration. It returns a structured QC result or raises `VideoTidakLolos`.

This remains the common post-render quality gate for either renderer.

### Current Remotion prototype contract

`remotion/props.schema.json` accepts:
- `title`
- `subtitle`
- `sceneDurationFrames` (90–180)
- `scenes[]` (1–6 entries), each with `label`, `caption`, and optional `layout`

The current composition is a visual text/card prototype. The renderer script accepts a props JSON path and an MP4 output path. The test workflow uses synthetic audio; that is not equivalent to production narration or music.

## 2. Compatibility finding

**The current Remotion composition is not yet a drop-in replacement for FFmpeg.**

The current props schema has no fields for footage paths, narration audio, subtitle timing, background music, audio mixing, or credits. Mapping `narasi` to `caption` alone would lose the existing subtitle timing and media behavior.

Do not route production jobs to the current prototype until the media contract and output behavior are implemented and tested.

## 3. Proposed adapter boundary

Keep the public `rakit(...)` call contract stable. A future internal renderer strategy may select between:

- `ffmpeg`: current implementation and default.
- `remotion`: opt-in implementation, disabled unless explicitly configured.

Proposed safety behavior:

1. Default renderer remains FFmpeg when no explicit opt-in is present.
2. Remotion selection is explicit and initially limited to isolated test jobs.
3. Adapter writes only inside the supplied job `workdir`; use a unique temporary props file and output path.
4. Adapter invokes the existing Node renderer with argument arrays (never shell-concatenated user input), captures exit status, and enforces a bounded timeout.
5. On Remotion failure, fallback may be offered only when a future caller explicitly enables fallback. The initial production default must not silently switch renderers.
6. The selected output is passed through the same `periksa_video` quality gate before it can be accepted.
7. Preserve the existing `rakit` metadata keys and SHA-256 behavior so `produksi_video` and downstream consumers remain compatible.

No adapter or feature flag is implemented by this design document.

## 4. Required Remotion media contract before integration

A future schema revision must explicitly model:

- Video source for each scene, including safe local asset resolution.
- Narration audio for each scene.
- Narration text and subtitle timing (or a documented deterministic timing algorithm).
- Scene duration derived from actual narration duration and the existing pause policy.
- Optional licensed background music and volume.
- Audio sample rate, channel layout, codec, and loudness target.
- Output dimensions, frame rate, pixel format, and maximum duration.
- Credit/attribution data must remain in the existing production metadata path; it must not be silently dropped by rendering.

Avoid passing arbitrary remote URLs directly to the renderer. Production assets should be staged and validated locally by the existing pipeline.

## 5. Test plan and acceptance gates

Before any production integration is proposed:

1. **Contract tests:** Python scene data maps deterministically to the versioned Remotion props schema.
2. **Asset validation:** missing, empty, unreadable, or unsupported media fails before rendering.
3. **Duration parity:** output duration follows narration duration plus the established per-scene pause policy.
4. **Subtitle parity:** all narration is represented, readable, correctly timed, and does not overlap unintended scene boundaries.
5. **Audio parity:** narration remains audible; optional music is mixed at the configured level; output loudness and clipping are checked.
6. **Renderer process tests:** success, non-zero exit, missing executable, timeout, malformed props, and interrupted render are covered.
7. **Fallback tests:** fallback is exercised only when explicitly enabled and must use the unchanged FFmpeg path.
8. **QC parity:** both renderer outputs pass the same `pipeline/qc.py` gate.
9. **Regression tests:** existing Python tests, production orchestration tests, checkpoint tests, and current FFmpeg behavior remain green.
10. **Artifact review:** inspect the complete rendered video and audio, not only a contact sheet or ffprobe metadata.

The isolated CI prototype remains a test artifact. It is not evidence that production media parity has been achieved.

## 6. Explicitly out of scope

Until separate explicit approval:

- Do not modify `pipeline/produksi.py`, `pipeline/editor.py`, `pipeline/orchestrator.py`, QC, manifests, Drive integration, or publisher workflows.
- Do not change production workflow triggers, concurrency, or automatic scheduling.
- Do not upload to YouTube or change the PRIVATE upload policy.
- Do not deploy to Vercel or merge this draft PR.
- Keep FFmpeg available as the current production renderer and fallback.

## 7. Next implementation gate

The next safe engineering task, if authorized, is to extend the isolated Remotion prototype with a **local-media test contract** and test narration/footage/music using synthetic or explicitly approved test assets. Keep that work in the prototype branch and CI. Only after parity evidence and a separate approval should a production adapter be implemented.


## 8. Phase 3.1 local-media prototype status

An isolated `MediaContractShort` composition has been added for CI-only validation. It uses two local synthetic MP4 clips, two per-scene synthetic WAV narration tracks, and one synthetic WAV music track. The props validator rejects remote URLs, path traversal, unknown keys, and unsupported file extensions.

The test workflow generates these assets under `public/remotion-test/`, validates the contract, renders a six-second 1080×1920/30fps MP4, and checks for both video and audio streams. This remains a synthetic-media integration test: it does not yet establish subtitle synchronization, production footage compatibility, real narration intelligibility, loudness compliance, or full production parity.

The first workflow attempt for this addition was cancelled while the branch was receiving successive commits. Treat the test as **pending** until a stable CI run completes successfully.


## 9. Phase 3.2 dynamic timing prototype status

An additional isolated `DynamicMediaContract` composition now derives each scene's duration from the actual local narration file duration using `ffprobe`, rounded up to 30 fps, then adds the existing 0.35-second scene pause. The generated scene props carry separate narration and total scene frame counts.

Subtitle cues are generated deterministically in groups of four words. Their display time is distributed across the measured narration duration in proportion to each chunk's character length, matching the existing FFmpeg editor's broad allocation method. The composition renders local footage, narration, timed subtitle overlays, and background music; the test manifest caps music gain at 0.20 (default 0.12).

The CI workflow now renders this timed composition from generated props, verifies H.264/yuv420p 1080×1920 at 30 fps and AAC 48 kHz stereo, checks duration/frame counts, invokes the existing `pipeline.qc.periksa_video` gate, and checks that the mixed audio is non-silent and below digital clipping. All inputs remain synthetic and local. This is an isolated parity experiment, not approval to switch production rendering.

Important limitation: proportional subtitle timing is a deterministic estimate, not word-level forced alignment. The synthetic audio cannot establish real speech intelligibility, subtitle linguistic alignment, or production loudness parity. A real-content review and regression comparison are still required before any production adapter is considered.


## 10. Phase 3.3 isolated Python scene adapter

Added `scripts/remotion_adapter.py` and `tests/test_remotion_adapter.py` on the prototype branch. The adapter accepts the same scene field names already produced by `produksi_video` (`klip`, `audio`, `narasi`) plus the local music file, validates supported non-empty local assets, copies them into a dedicated staging directory under generated safe filenames, and returns the local-media manifest shape consumed by the Remotion timing prototype.

This is deliberately a standalone test utility: `pipeline/produksi.py`, `pipeline/editor.py`, `pipeline/orchestrator.py`, production workflows, QC, manifests, Drive, and YouTube remain unchanged. No production module imports this adapter and no production job can select Remotion. Tests cover field mapping, staged file creation, scene-count bounds, missing assets, and unsupported media extensions.

The adapter currently establishes the Python-to-manifest boundary only. It does not yet launch the Remotion renderer, implement fallback, preserve or emit production credits, or prove real-media parity. Those remain separate gates before any production integration proposal.


## 11. Phase 3.4 adapter-to-render CI verification

The isolated CI workflow now exercises the Python adapter with production-shaped scene dictionaries and synthetic local media. It validates the media files with real `ffprobe` before staging, generates audio-derived timing props from the adapter manifest, renders the resulting `DynamicMediaContract` MP4, and runs the shared `pipeline.qc.periksa_video` gate.

Verified on 2026-12-27, commit `3233918b4d39c6cb214cdd0c12540737db99822d`:
- Remotion Prototype workflow run #171: **success** (all 39 job steps successful).
- Safe End-to-End Regression workflow run #1268: **success**.
- Adapter render: H.264, 1080×1920, 30 fps; AAC audio, 48 kHz stereo; 6.741 seconds.
- The artifact includes the adapter manifest, MP4 renders, ffprobe metadata, audio analysis, and contact sheets.

This closes the synthetic adapter-to-render CI gate only. The staged footage is generated test footage and the narration/music are synthetic test audio. The contact sheet confirms scene overlays and composition, not real-footage quality or intelligible speech. The shared QC gate does not assess subtitle-to-speech alignment, loudness targets, perceived audio balance, or licensing. No production integration is authorized or implemented.

## 12. Remaining gates before any production integration

1. Review approved real footage, narration, and licensed music through the isolated adapter; verify codec/container variants actually used by production.
2. Compare FFmpeg and Remotion outputs from identical source assets for scene duration, subtitle timing/readability, narration continuity, music balance, and credits/attribution.
3. Add objective loudness measurements and explicit thresholds; non-silent audio and no digital clipping alone are insufficient.
4. Add renderer process tests for timeout, interrupted render, missing Node/Remotion executable, non-zero exit, and cleanup of temporary files.
5. Preserve the exact `rakit(...)` return contract and downstream SHA-256/metadata behavior in any future adapter design.
6. Obtain separate explicit approval before touching production modules or workflows.

Until those gates pass, FFmpeg remains the production renderer. The Remotion adapter remains an isolated test utility; no production jobs, Drive, manifests, YouTube, automatic schedule, or deployment are connected.


## 13. Phase 3.5 isolated audio-normalization parity experiment

The production FFmpeg editor applies `loudnorm=I=-16:TP=-1.5:LRA=11` after combining narration and optional background music. The Remotion composition previously emitted its audio mix without that final normalization stage. Added an isolated post-render normalizer, `scripts/normalize_remotion_audio.mjs`, which stream-copies the rendered video and applies the same FFmpeg loudness filter to the mixed audio, encoding AAC at 128 kb/s.

The normalizer rejects missing arguments, identical input/output paths, and non-MP4 paths; its process has a bounded timeout. Unit tests validate the exact stream mapping and production loudness filter. The Remotion CI additionally measures integrated loudness and true peak from the normalized output and retains both raw and normalized artifacts.

This is an audio-chain compatibility improvement, not proof of perceptual parity. Synthetic tones do not establish dialogue intelligibility, narration/music balance for speech, or loudness behavior across real content. The real-media comparison gate remains open; no production module or workflow is changed.
