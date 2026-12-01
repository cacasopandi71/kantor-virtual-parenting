# Albiruni Studio — Advanced Automation & Quality Policy

Status: design baseline for the Advanced / 3D Virtual Office / Quality-first decision.
This document preserves the current production pipeline and defines additive gates.
It does not authorize automatic public YouTube publication.

## 1. Operating principles

- Keep the current GitHub Actions production workflow, LLM router, source configuration,
  Drive review handoff, CEO Google OAuth, and public status projection.
- Automation may coordinate work, retry transient failures, and route tasks to providers.
- CEO approval remains required for editorial release. Publisher remains separately armed.
- Public activity is an aggregate stage projection only. Never publish employee identity,
  job identifiers, titles, prompts, source notes, Drive URLs, provider usage, or credentials.
- Provider fallback is not permission to exceed free-tier limits or incur charges.

## 2. Existing quality controls (retain)

1. Research uses the curated source records in `config/sumber.json`.
2. The script schema and deterministic checks remain mandatory.
3. Penjaga evaluates warmth, accuracy, and age suitability on a 1–5 scale;
   each dimension must meet `config/pipeline.json`'s configured minimum (currently 4).
4. Every script claim must be marked supported by the supplied source summary.
   Unsupported or unclear claims trigger revision/rejection.
5. The reviewer LLM uses a reversed provider order where possible to reduce
   author/reviewer self-review bias.
6. Final video QC checks file integrity, video/audio streams, 1080x1920 dimensions,
   30 fps, and maximum duration.
7. Footage/music licensing metadata and the Google Drive human review handoff remain
   mandatory before release.

Important limitation: the LLM reviewer does not independently browse the web.
The quality of source summaries in `config/sumber.json` remains a critical dependency.

## 3. Additive quality gates

The following are target controls to implement and test incrementally; do not describe
them as active until their code and tests have landed.

### Gate A — Evidence and fact audit
- Require every factual claim to reference a configured source ID.
- Reject missing, unknown, or duplicate source references.
- Preserve source URL and source organization in the private production manifest.
- Flag medical, diagnostic, developmental-milestone, or safety claims for mandatory
  human review; an LLM score cannot waive this rule.

### Gate B — Editorial quality
- Keep the existing 1–5 QA thresholds as the blocking script gate.
- Add a separate weighted 100-point editorial score only after a validated rubric
  and repeatable test set exist.
- Proposed dimensions: evidence/accuracy 25, narrative clarity 20, age suitability
  15, audio 10, visual continuity 10, accessibility/subtitles 10, SEO/title 5,
  licensing/compliance 5.
- A weighted score must never override a hard failure in evidence, safety, copyright,
  or technical QC.

### Gate C — Media quality
- Validate that every scene has a matching clip and narration.
- Detect missing/empty audio, missing subtitle files, invalid render output, and
  unexpected aspect ratio/frame rate.
- Record technical QC outcomes in the private manifest; expose only aggregate stage
  status publicly.

### Gate D — Human release
- Production output goes to Drive's Menunggu-Review folder.
- Only CEO-authorized approval may move content to the approved publishing path.
- Publisher stays disabled unless the owner explicitly arms its separate automation
  switch and the expected YouTube channel ID is configured.
- Videos remain private by default under the existing publishing policy.

## 4. Advanced automation policy

- Retry only transient provider/network errors with bounded attempts and backoff.
- Do not retry invalid content indefinitely; route it to revision or human review.
- Use idempotent job identifiers and prevent duplicate upload/approval side effects.
- Provider fallback order remains configuration-driven. Log provider name and outcome
  privately, never API keys or request payloads.
- A missing provider key, exhausted quota, or provider outage must fail safely and
  preserve the job for later retry.
- No automatic provider installation or paid-plan upgrade.

## 5. Shared 3D office presentation

Both pages now load `public/js/virtual-office-engine.js`, a shared engine module that owns the Three.js renderer, camera, lighting, and avatar construction. The CEO dashboard keeps its private identity, provider racks, workflow cards, schedules, video packages, and controls in its authenticated page layer. The public office uses anonymous role-level avatars and its own privacy-safe scene presentation; it consumes only the sanitized `/api/public-office` projection. This is the first shared-engine milestone: shared rendering and avatar primitives are in place, while extraction of every room/furniture asset into a single scene builder remains a follow-up task. Room zones represent:
- Research & Strategy
- Production Studio
- Quality Control
- CEO / Editorial

Decorative character animation is not an attendance signal. The authoritative activity
labels and freshness indicator continue to come from `/api/public-office` polling.
The CEO 3D dashboard remains the private, authenticated source of the richer office experience. Its identity, provider, approval, video, and internal workflow controls are not included in the public page.

## 6. Acceptance criteria

- Existing homepage, /office, /ceo, Google OAuth, and public activity endpoint remain intact.
- CEO and public pages import the same shared 3D renderer/avatar module; the module contains no employee identities, credentials, or workflow data.
- Public office remains usable on mobile and respects `prefers-reduced-motion`.
- Public response contains only its explicit allowlist projection.
- Existing script QA and video QC tests continue to pass.
- New tests cover source-reference validation, hard-failure precedence, retry bounds,
  and duplicate job protection before those controls are enabled.
- No deployment or production publisher activation is implied by merging this policy.
