# Remotion → CEO Review → Publisher handoff

## Current state

The illustrated pilot workflow produces a review-only MP4 artifact. It does not create a production manifest, upload to Drive, or dispatch YouTube Publisher. The existing review path in `pipeline.review.antar_ke_review` is the supported handoff: it requires a complete `production` provenance block, uploads the MP4 and companion JSON into `Menunggu-Review`, then stores a manifest with `stage=ceo` and `status=waiting`.

The existing Publisher then requires the signed CEO dashboard approval, the video and companion JSON in `Disetujui`, matching checksums, and the expected YouTube channel. The Publisher itself enforces PRIVATE upload. The Remotion pilot must not bypass any of these gates.

## Why the pilot cannot be sent directly today

The current pilot metadata identifies the Remotion renderer, ArdiNeural voice, measured audio duration, and subtitle timing quality. It does not yet carry all required production evidence:
- source script and its canonical SHA-256;
- actual LLM/provider provenance;
- actual TTS provider;
- music license ID or an explicit truthful no-music record;
- traceable generated-media/illustration provenance;
- human QA scores for warmth, factual accuracy, and age suitability.

The existing production validator rejects a manifest missing `script_sha256`, `llm_provider`, `tts_provider`, `music_id`, `credits`, `clips`, or valid QA scores. These fields must not be guessed or filled with fabricated values.

## Offline package validator

`scripts/validate_remotion_publisher_handoff.py` validates:
1. H.264 1080×1920 at 30 fps;
2. AAC stereo 48 kHz audio and a bounded duration;
3. script checksum consistency;
4. explicit production/provider/media provenance;
5. recorded human QA and reviewer/time;
6. subtitle timing quality as either `word-boundary` or explicitly `estimated`.

On success it writes a canonical manifest with `stage=arsip`, `status=ok`, and a `production` block compatible with `pipeline.production.periksa_produksi`. This is a local/offline preparation step only.

Example command (replace paths only with the actual reviewed files):

```bash
python scripts/validate_remotion_publisher_handoff.py \
  --video /path/to/reviewed-render.mp4 \
  --metadata /path/to/remotion-render-metadata.json \
  --script /path/to/canonical-source-script.json \
  --evidence /path/to/verified-production-evidence.json \
  --out /path/to/output/manifest.json
```

A successful exit means the offline package checks passed; it does not mean Drive accepted the package or that CEO approval exists.

## Critical enforcement boundary

`pipeline.review.antar_ke_review` now invokes `pipeline.remotion_review_gate.validate_remotion_review_gate` after the generic production checks and before calculating upload checksums or calling Drive. For manifests with `production.renderer == "Remotion"`, this gate verifies the canonical script checksum, QA threshold and human-review record, narration metadata, and the recorded FFprobe profile against a fresh FFprobe of the exact video file. A mismatch raises `SiapKirimGagal` before either Drive upload begins. Non-Remotion manifests bypass this Remotion-only gate and retain the existing path. Regression tests live in `tests/test_remotion_review_gate.py` and `tests/test_review.py`; the isolated workflow runs both suites.

After an offline manifest has passed and a separately authorized Drive transfer is intended, the existing command shape is:

```bash
python -m pipeline.review antar /path/to/manifest.json /path/to/reviewed-render.mp4
```

**Do not run this command as part of local validation.** It contacts Drive and uploads the MP4 and JSON companion into `Menunggu-Review`. It requires the existing Bridge configuration and credentials in the execution environment. No credentials should be pasted into chat.

## Safe handoff sequence

1. Run the offline validator using the MP4, Remotion metadata, canonical source script, and separately verified evidence file.
2. Stop if any provenance or QA field is absent. Do not synthesize QA scores.
3. The `antar` function independently rechecks the Remotion manifest and probes the exact MP4 before any Drive write.
4. Only after explicit authorization for the actual Drive transfer, call the existing `pipeline.review` handoff to send the MP4 and JSON companion to `Menunggu-Review`.
5. Let the CEO inspect the actual Drive package and use the existing authenticated dashboard approval endpoint.
6. Let the existing Publisher workflow perform the PRIVATE upload, with its own signature, checksum, channel, and idempotency checks.

## Non-goals and safeguards

- No Drive API call or upload is made by the offline validator.
- No YouTube API call or upload is made by the offline validator.
- No approval signature is created by the render workflow.
- No credentials are read or printed by the validator.
- No changes to `main`, Vercel deployment, Apps Script deployment, Publisher workflow, or production schedule.
- An estimated subtitle timeline remains explicitly labelled estimated; it is not promoted to word-boundary accuracy.

## Partial Drive transfer recovery

The current `pipeline.review.antar_ke_review` uploads the MP4 first and the companion JSON second. These are two separate Drive operations, not an atomic transaction. If the MP4 succeeds but the JSON upload fails, the MP4 can remain in `Menunggu-Review` without a complete local handoff manifest. The existing review tests explicitly cover this partial-transfer state.

Operator safeguards:
- Treat a failed handoff as **PARTIAL**, not as a clean rollback.
- Do not blindly rerun the upload: first inspect `Menunggu-Review` for the exact content ID and confirm the file's size/checksum.
- Do not create a CEO approval for a partial package.
- Resolve or quarantine the orphan using the authorized Drive owner process; the automated Bridge intentionally does not expose general-purpose deletion for production files.
- Retry only after confirming the state of both the video and companion JSON. Preserve the audit trail.

This limitation does not affect the offline validator or read-only preflight; neither performs an upload.
