# QueueRepository v1 — staged integration plan

Status: design and incremental implementation only; no production workflow or database cutover is authorized by this document.

## 1. Current baseline

- pipeline/queue.py implements the legacy single-host JSON QueueStore.
- pipeline/neon_queue.py implements a PostgreSQL QueueRepository with explicit batch IDs, worker IDs, leases, fencing tokens, attempts, audit records, and CEO decision records.
- pipeline/orchestrator.py currently executes production stages synchronously and does not instantiate either queue implementation.
- QueueRepository v1 is not yet wired into the production pipeline. Passing its database acceptance suite does not establish end-to-end workflow compatibility.
- PostgreSQL acceptance runs against an ephemeral PostgreSQL service in GitHub Actions. No Neon migration is implied.

## 2. Approved lifecycle decisions (2026-12-04)

1. **QC boundary: option A.** `qc_passed` means rendering and technical QC have completed successfully. Drive review upload and durable manifest handoff are separate, recoverable operations. A Drive upload failure must not force a successful technical QC stage to rerun.
2. **CEO approval authority: option A (confirmed 2026-12-04).** The GitHub manifest on the protected production workflow path, carrying the HMAC signature created by the authenticated CEO dashboard endpoint, is the authoritative decision record. Google Drive stores the paired production artifacts and their review/approved locations; folder location alone is not proof of approval. Neon may store an immutable mirror for queue coordination and audit, but it must not independently authorize publishing. The mirror must retain the signed source-event identity, authenticated CEO actor, source timestamp, and idempotency key, and reconciliation must reject conflicting or unverifiable decisions.

The existing YouTube publisher must continue enforcing its current CEO approval gate. A Neon queue state such as `qc_passed`, `waiting_ceo`, or a mirrored approval record is not by itself permission to publish.

## 3. Target boundary

Introduce a queue-aware worker boundary around one production job, not around a whole batch and not around a long-lived GitHub Actions run.

A queued job payload preserves the legacy input contract:
- topic (required non-empty string)
- pillar (string; defaults to empty)
- age (non-empty string; defaults to 2-5 tahun)
- stable job_id and batch_id

The worker calls a refactored, resumable per-job orchestration function. The current monolithic orchestration must not simply be placed behind claim_next() without lease heartbeats, cancellation, restart checkpoints, and side-effect idempotency.

## 4. Lifecycle mapping

| Pipeline milestone | Queue state / operation | Required condition |
|---|---|---|
| Job accepted | queued via create_batch() | Validate inputs and persist stable IDs |
| Worker starts | processing via claim_next() | Unique worker identity; retain returned fencing token |
| Long-running work | heartbeat() | Renew lease before expiry; stale worker must stop mutating outputs |
| Recoverable stage error | retry_pending via fail() | Repository owns retry state and attempt count |
| Terminal processing error | failed via fail() | Retry budget exhausted |
| Render and technical QC complete | qc_passed via complete() | Persist artifact references and QC evidence; no Drive dependency |
| Drive review handoff complete | waiting_ceo via submit_for_ceo() | Only after Drive upload and manifest are durably recorded |
| CEO decision mirrored | approved via mirror_ceo_decision_from_github(batch_id, job_id) | Verify GitHub manifest HMAC, CEO allowlist, source timestamp, package binding, and idempotency; Neon remains non-authoritative. Requires migration 0002, currently draft only |

Drive upload and manifest persistence are a separately recoverable handoff after `qc_passed`. Use deterministic idempotency keys and reconcile existing Drive artifacts before retrying an upload.

## 5. CEO approval authority and synchronization

The signed GitHub manifest is authoritative for CEO approval in the initial integration:
- The CEO decision is made by the existing authenticated dashboard endpoint and recorded as a signed HMAC event in the GitHub manifest. The manifest must be loaded from the trusted repository/branch before verification.
- Neon receives an immutable mirror only after reconciliation verifies the original decision, CEO actor, source decision ID, and timestamp.
- Mirror ingestion is idempotent. Replaying the same source decision must not create a second decision; a conflicting decision for the same job must be quarantined for review.
- The publisher continues to consult its existing CEO approval gate. It must not trust a Neon-only status transition or mirrored record as a replacement for that gate. `QueueRepository.mirror_ceo_decision_from_github()` now loads the manifest from the fixed repository/branch/path on GitHub `main`, verifies the signed event, and persists an immutable mirror transactionally. The lower-level manifest method is private. Raw-argument `decide_ceo()` calls fail closed with SOURCE_RECEIPT_REQUIRED. The mirror method is not yet wired to the worker/orchestrator and requires migration 0002, which remains unapplied.
- Any future move to Neon as approval authority requires a separate security review, explicit implementation plan, and approval.

## 6. Implementation phases

### Phase A — pure orchestration extraction (no database dependency)
- Extract a per-job function with explicit inputs and structured outputs.
- Preserve current CLI behavior by having the CLI call the extracted function.
- Separate research/script/render/QC from Drive handoff and manifest persistence where practical.
- Add regression tests proving output/manifest shape, activity lifecycle, and failure behavior remain compatible.
- Make external side effects idempotent by stable job identity; do not duplicate Drive uploads or overwrite a different artifact on retry.

### Phase B — worker lifecycle (repository interface injected)
- Define a small repository protocol used by the worker; business-stage modules must not import Neon configuration.
- Add worker identity, configurable lease duration, heartbeat interval shorter than the lease, and graceful shutdown.
- A worker that loses its lease/fencing token must not persist manifests, upload to Drive, or publish.
- Persist checkpoints/output references before the next side-effecting stage.
- Test lease expiry during render, heartbeat failure, process restart, duplicate delivery, and stale-worker side-effect prevention.

### Phase C — staging adapter integration
- Use only a dedicated staging database and an explicitly approved migration.
- Seed synthetic batches and run at least two concurrent workers.
- Verify one active job per batch, bounded retries, global stale recovery, idempotent Drive handoff, audit completeness, and CEO decision synchronization.
- Keep production queue and publisher untouched.
- Add a staging-only feature flag and prove it cannot be enabled in production accidentally.

### Phase D — controlled cutover proposal
- Produce migration/rollback runbook, data reconciliation plan, monitoring and alert thresholds, and an explicit cutover diff.
- Compare legacy JSON queue and Neon state during a shadow period before any authority switch.
- Require separate approval for external SQL migration, production data changes, merge, and deployment.

## 7. Phase A implementation status (incremental)

The current branch has introduced the following safeguards in `pipeline/orchestrator.py`:

- A durable `qc-checkpoint.json` is atomically written after render, technical QC, and subtitle validation succeed. The checkpoint records the stable job ID, an input fingerprint (request, source configuration, music licenses, Drive folder configuration, music selection, and font), video path and SHA-256, QC evidence, and the QC manifest.
- A retry with the same job ID and matching fingerprint validates the checkpoint, verifies the video checksum and subtitle, and skips research/render. A different input fingerprint, changed/missing artifact, unsafe artifact path, or existing workdir/manifest collision is rejected rather than overwritten.
- Before the first external Drive handoff side effect, the checkpoint is advanced to `drive_handoff_started`. A retry replays the same deterministic upload requests; the Bridge reuses completed files by idempotency key and refuses a second session when the earlier session is still pending.
- If the final CEO-waiting manifest was already durably saved, a retry recognizes it only when its job ID, lifecycle state, and video SHA-256 match the checkpoint.

The branch now also contains a content-addressed Drive upload contract:

- The Python adapter computes SHA-256 from the local artifact and derives a stable idempotency key from destination folder, deterministic filename, and content checksum.
- The Apps Script Bridge searches the allowed review folder for that key using Drive `appProperties`. It reuses exactly one matching file only after validating name, MIME type, size, parent folder, SHA-256 metadata, and the actual Drive MD5 checksum; conflicting or duplicate matches fail closed.
- The Bridge reserves a pending key in Script Properties **before** creating a resumable upload session. A retry that cannot yet find a completed file is rejected while the reservation exists, rather than opening a second session.
- After the upload returns a Drive file ID, the Python adapter calls `complete_upload`. The Bridge verifies the file's idempotency metadata and actual MD5 checksum, then clears the pending reservation. If the client dies after upload completion but before confirmation, the next create request finds and reuses the completed file, then clears the reservation.
- A retry from `drive_handoff_started` replays the same deterministic video and manifest uploads. Completed files are reused by idempotency key, so a crash after video upload or after both uploads does not create duplicates. A stale pending reservation with no matching completed file remains a manual-reconciliation case. No automatic reservation expiry is used because expiry could permit a duplicate while an earlier resumable session remains valid.

**Deployment boundary:** these changes are only committed to the feature branch. The deployed Apps Script Bridge and production pipeline have not been changed. The new Python adapter and Apps Script Bridge contract must be deployed together; do not run the new adapter against the old deployed Bridge. Deploying/updating the live Apps Script Bridge is a separate external operation and requires explicit approval. Until then, no actual Drive upload is to be attempted from this branch.

## 8. Phase B implementation status (initial worker primitive)

The branch now includes `pipeline/worker.py`, a repository-agnostic worker primitive:

- `QueueWorkerRepository` is a structural protocol; importing the worker does not import Neon configuration or create a database connection.
- `WorkerConfig` validates worker identity, lease duration, and a heartbeat interval shorter than one third of the lease.
- `LeaseGuard` renews the claim on a background thread, retains the original fencing token, and fails closed on heartbeat errors, token changes, or an overdue heartbeat.
- `run_once` claims at most one job, supplies the guard to the processor, calls `complete` only while the lease remains valid, and calls `fail` only when the processor fails while the lease is still owned.
- A processor must call `guard.assert_active()` immediately before each external side effect. The current worker primitive is not yet wired to the production orchestrator or Drive handoff.

Offline tests cover heartbeat renewal, heartbeat failure, fencing-token change, retryable processor errors, empty claims, and result validation. These tests use a fake repository; they do not prove Neon runtime connectivity or concurrent end-to-end production processing.

The branch also now contains `pipeline/artifacts.py`, an S3-compatible Neon Object Storage adapter:

- It is inert at import time and supports an injected client for offline tests.
- Artifact keys are content-addressed by batch, job, artifact type, and SHA-256. Existing objects are reused only when metadata, size, content type, SHA-256, and MD5 match.
- Downloads are written to a temporary file and atomically renamed only after checksum and size verification.
- `boto3` is added as a runtime dependency. The adapter expects branch-scoped `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_ENDPOINT_URL_S3`, `AWS_REGION`, and `NEON_ARTIFACTS_BUCKET`.

**Durable artifact prerequisite — staging bucket provisioned:** the private Neon Object Storage bucket `kvp-staging-artifacts` now exists only on Neon branch `staging` (region `ap-southeast-1`). Vercel Preview environment variables for the feature branch `feat/neon-queue-repository-v1` are scoped to that branch and contain the S3 endpoint, region, bucket, and a dedicated read/write credential. No Production target was added. The bucket currently contains zero objects; no object upload smoke test has been performed.

## 9. Acceptance gates before staging worker integration

- [x] Meaning of `qc_passed` and Drive handoff boundary approved (option A).
- [x] CEO approval source of truth selected (GitHub manifest HMAC, option A; confirmed 2026-12-04). Drive folder location is not an approval signal; Neon stores only an immutable mirror.
- [ ] Per-job orchestration is resumable and side-effect idempotent.
- [ ] Worker lease/heartbeat/fencing behavior tested under concurrency and process failure.
- [ ] Existing YouTube CEO approval guard remains intact.
- [x] Staging storage credential and Vercel Preview variables are isolated from production (branch-scoped; no Production target).
- [ ] Separate explicit approval received before running the Neon migration.

## 10. Explicitly out of scope

This plan does not run SQL, apply migrations/neon/0001_queue_repository_v1.sql to Neon, change production authentication, alter the existing Drive/YouTube approval policy, merge the feature branch, or deploy to production.


### Phase B.1 — durable QC artifact composition

The branch now includes `pipeline/worker_artifacts.py`:

- `build_qc_artifact_processor()` composes an injected render/QC callback with the injected artifact store. It requires an explicit successful technical QC result and a valid local video file.
- It asserts lease ownership immediately before and after the object-storage write. If the lease is lost during an upload, the content-addressed object may remain, but the stale worker cannot commit the queue result; a retry can safely reuse the object.
- The queue result contains the immutable `ArtifactRef`, QC status, artifact type, and non-file metadata; it deliberately omits the worker-local video path.
- Tests cover durable reference persistence, QC failure before upload, and lease loss during upload. The tests use fakes and do not contact Neon Object Storage.

**Historical blocker — resolved at repository/outbox layer:** the concern that a Drive handoff worker would need to reclaim a `qc_passed` production job is no longer current. `QueueRepository.complete()` now atomically records the QC artifact and enqueues a `drive_review_handoff` row in `production_outbox`; the separate worker claims that event through `claim_outbox_next()`, not through `claim_next()`. `complete_drive_handoff()` validates the outbox lease and transitions the job from `qc_passed` to `waiting_ceo` transactionally. The remaining boundary is orchestration: intake, render/QC, and outbox runners are separate explicit staging commands and have not yet been joined into a single lifecycle runner or exercised against live staging services.


### Phase B.3 — Drive Handoff Processor

Implemented on the feature branch as `pipeline/outbox_drive.py` with offline coverage in `tests/test_outbox_drive.py`.

- Consumes only the `drive_review_handoff` event and requires a video ArtifactRef plus a review manifest whose ID matches the event job ID.
- Downloads the object through the injected branch-scoped artifact store and independently verifies SHA-256, MD5, and byte length before any Drive write.
- Uploads the video and its JSON review manifest separately, checking the lease immediately before each Drive mutation.
- Uses stable filenames and the existing Drive Bridge content-derived idempotency key. If video upload succeeds but JSON upload fails, retry reuses the video and resumes the manifest upload.
- Returns a receipt containing both Drive file IDs, URLs, hashes, size, and reuse indicators. The outbox worker commits that receipt only after its lease remains active.
- Does not move files into approval folders, create a CEO decision, or authorize publishing.

**Validation:** the latest observed CI for HEAD `abcba4f27c6480a18eaad247a43a57ace19c6cae` passed the PostgreSQL QueueRepository acceptance workflows on push and pull request, Safe End-to-End Regression, Drive Bridge tests, Dashboard/CEO authentication tests, and Neon Auth staging security tests. These are offline/ephemeral CI validations; no live Drive calls, object uploads, Neon migrations, merge, or deployment were performed.

### Phase B.2 implementation status (2026-12-04)

The first repository implementation is now present on `feat/neon-queue-repository-v1`:

- `QueueRepository.complete()` validates a durable `artifact_ref`, inserts the immutable artifact record, and inserts a deterministic `drive_review_handoff` outbox event containing the immutable artifact reference and the validated job manifest in the same PostgreSQL transaction as `processing -> qc_passed`.
- Completion retries verify the same artifact and event identity; conflicting references or payloads fail with an idempotency error. Legacy results without `artifact_ref` remain supported and do not create a Drive handoff event.
- The outbox adapter now exposes claim, heartbeat, failure/retry, stale-lease recovery, and fenced Drive-handoff completion methods.
- A successful handoff atomically marks the outbox event delivered and transitions the job from `qc_passed` to `waiting_ceo`; it does not create a CEO decision or authorize publishing.
- Drive receipt replay is accepted only when the receipt matches the already stored receipt.
- PostgreSQL acceptance tests were added for artifact/outbox atomicity, lease fencing/recovery, retry claiming, invalid artifact rollback, and the CEO approval boundary.

**Validation status:** GitHub Actions run [#31](https://github.com/cacasopandi71/kantor-virtual-parenting/actions/runs/47235723860) completed successfully, followed by [#32](https://github.com/cacasopandi71/kantor-virtual-parenting/actions/runs/47235892802), which passed all 71 tests in 1.826 seconds, and [#38](https://github.com/cacasopandi71/kantor-virtual-parenting/actions/runs/47236282466), which passed all 72 tests in 2.023 seconds after enforcing review-manifest identity before upload. Its PostgreSQL 16 service applied the migration only inside a unique disposable CI schema and passed the queue/PostgreSQL/orchestration/worker/artifact suite, including receipt replay/conflict protection. Neon Auth staging security workflow [#94](https://github.com/cacasopandi71/kantor-virtual-parenting/actions/runs/47235723754) follow-up [#96](https://github.com/cacasopandi71/kantor-virtual-parenting/actions/runs/47235892945), and [#105](https://github.com/cacasopandi71/kantor-virtual-parenting/actions/runs/47236282497) also passed. This validates the adapter against ephemeral CI PostgreSQL, not against Neon staging. No Neon migration or live Drive operation has been executed.

### Phase B.2 — durable Drive handoff through the existing outbox schema

A schema review found that migration `0001_queue_repository_v1.sql` already defines both `production_artifacts` and `production_outbox`. The current Python repository adapter does not yet expose methods for either table, so these tables are not operationally integrated.

The next adapter increment should use the existing schema rather than add another job status or let Drive handoff reclaim a `qc_passed` production job:

1. In the same PostgreSQL transaction that changes a worker job from `processing` to `qc_passed`, validate and insert its immutable artifact reference into `production_artifacts`.
2. In that same transaction, enqueue one deterministic `drive_review_handoff` event in `production_outbox`. Its payload carries the artifact reference and only the manifest metadata required by the Drive handoff stage. A stable `event_key` prevents duplicate handoff events.
3. A dedicated outbox worker claims events using `FOR UPDATE SKIP LOCKED`, a lease, worker identity, and monotonically increasing fencing token. It downloads the object through `NeonArtifactStore.get_file()`, which verifies bucket, metadata, checksum, and size before returning a local file.
4. The Drive callback must assert the outbox lease immediately before each Drive mutation and use the existing deterministic Drive Bridge idempotency contract.
5. Only after Drive files and the review manifest are durably reconciled should the outbox event be marked delivered and the production job transition from `qc_passed` to `waiting_ceo`. Those two database changes must be one transaction.
6. A lost lease leaves the event recoverable. A retry reuses the same Drive idempotency keys; it must never open a second upload session while an earlier resumable session is unresolved.

Required repository API proposal (not yet implemented):
- `claim_outbox_next(worker_id, lease_seconds, event_types)`
- `heartbeat_outbox(outbox_id, worker_id, fencing_token, lease_seconds)`
- `complete_drive_handoff(outbox_id, worker_id, fencing_token, drive_receipt)`
- `fail_outbox(outbox_id, worker_id, fencing_token, error, retry_after_seconds)`
- `recover_stale_outbox(limit)`

The outbox lease is separate from the production-job lease. A delivered outbox event must not be re-claimed, and an event for an artifact without a valid private-bucket `ArtifactRef` must fail closed. CEO approval remains a separate later decision sourced from Google Drive; successful Drive handoff only moves the job to `waiting_ceo`.

**No Neon migration was run for this design review.** The DDL exists only as a repository migration file and has been used only in disposable local/CI PostgreSQL schemas.

### Phase B.3 — hardening Drive handoff retry semantics

The Drive handoff processor now derives the review manifest timestamp from the immutable
outbox `created_at` value (falling back only to the original manifest timestamp). It
does not generate a fresh timestamp during retries, so the manifest bytes and Drive
content-derived idempotency key remain stable after a partial handoff. Job IDs are
validated against the safe path-segment format before they are used in temporary
filenames. Offline regression tests cover stable retry identity and path traversal
rejection. These changes remain unvalidated by GitHub Actions until the queue workflow
is runnable from an enabled/default-branch workflow definition; no Drive or Neon writes
were used for these checks.

### Phase B.4 — explicit staging runtime composition

Added `pipeline/staging_outbox_runtime.py` as an opt-in composition root for
`QueueRepository`, `NeonArtifactStore`, `DriveAppsScript`, and the outbox
worker. Importing the module is inert; building it performs configuration checks
only. Processing one event requires both `KVP_RUNTIME_ENV=staging` and
`KVP_ENABLE_STAGING_DRIVE_HANDOFF=true`, plus the explicit
`KVP_NEON_TARGET=staging` attestation and the exact private bucket
`kvp-staging-artifacts`. The runtime filters claims to
`drive_review_handoff` only. The factory does not run automatically and no live
database, object-storage, or Drive operation was performed.

The Drive processor additionally requires `payload.qc_passed is true`, matching
the atomic outbox payload written by QueueRepository. Offline tests cover the
staging opt-in gates and QC marker rejection. The CI workflow includes these
tests, but no GitHub Actions run has yet been observed for the latest branch
commits. This phase remains unvalidated pending a green CI run and controlled
staging configuration review.

### Validation checkpoint — 2026-12-04

GitHub Actions run **#59** for commit `f89087e831ac1c5ddad49846f5f62107d7aa863f`
completed successfully. The PostgreSQL 16 ephemeral CI service ran **94 tests**
across QueueRepository, orchestration, worker, outbox, Drive handoff, artifact
storage, and staging runtime composition. This includes the regression for lease
loss before upload and the end-to-end fake staging composition that verifies the
Drive receipt is committed through the outbox repository. No Neon database,
Neon Object Storage, or real Google Drive endpoint was contacted by this test
run. Neon Auth security workflow #139 for the same commit also completed
successfully.

This is CI validation of the branch code and fake/in-memory integration only.
It does not authorize or establish a successful live staging migration, object
write, Drive upload, production change, merge, or deployment.


### Phase B.4 — staging database endpoint pinning

A final static security review found that checking only `KVP_NEON_TARGET=staging`
was insufficient: a misconfigured `NEON_DATABASE_URL` could still point at the
production branch. The staging composition root now parses the DSN and requires
the exact writable hostname returned by Neon for branch
`br-green-bread-bizztdvg` (`ep-muddy-lab-biju22j8.c-5.ap-southeast-1.aws.neon.tech`).
The expected host is pinned in code rather than supplied by another environment
variable, so a matching but user-controlled label cannot bypass the check.
Tests reject a production endpoint even when all staging flags are set, and
reject a missing DSN. The PR path filter now includes both the runtime and its
tests.

**Validation:** endpoint-pinning guard tests are included in the latest successful QueueRepository acceptance CI on HEAD `abcba4f27c6480a18eaad247a43a57ace19c6cae`. CI used ephemeral PostgreSQL and test doubles only. No Neon SQL, Neon Object Storage write, Drive upload, merge, or deployment was performed.


### Phase A.1 — orchestrator integration blocker review (2026-12-04)

The current synchronous `pipeline.orchestrator._jalankan()` still performs research, script generation, render, technical QC, and Google Drive handoff in one invocation. It validates Drive configuration before starting and calls `_serahkan_ke_drive()` directly after QC. Therefore it cannot yet be used as the QueueRepository worker processor without violating the approved lifecycle boundary.

The existing `qc-checkpoint.json` is a local resumability aid for the legacy Drive handoff path; it is not yet a queue-owned durable checkpoint and does not by itself establish worker fencing around every external side effect. In particular, public activity updates, LLM/media provider calls, local checkpoint writes, and Drive handoff need explicit stage/lease boundaries before a queue worker can safely resume work.

Required next implementation slice (must remain feature-branch-only):
1. Extract a pure per-job render/QC service with explicit dependencies and a structured `QCResult` (`job_id`, immutable manifest metadata, local video path, SHA-256, QC evidence, request fingerprint). It must not instantiate Drive or write a CEO-waiting manifest.
2. Make the worker processor call `LeaseGuard.assert_active()` before and after each externally billable/provider operation and before persisting any checkpoint/result. If a provider cannot be interrupted, its output must remain uncommitted after lease loss and be safely reconciled on retry.
3. Persist the QC video through `NeonArtifactStore` using the existing content-addressed key. Verify the artifact reference and manifest/job binding before calling `QueueRepository.complete()`.
4. Let `complete()` atomically set `qc_passed`, register the immutable artifact, and enqueue `drive_review_handoff`; only the separate outbox worker may upload to Drive and move the job to `waiting_ceo`.
5. Preserve the legacy CLI behavior behind its current explicit production path until the new worker passes offline and staging acceptance tests. Do not make the old CLI silently switch queue backends.
6. Add tests for lease loss at each stage boundary, restart after render/QC, duplicate claim, provider timeout, no Drive calls from QC worker, and no CEO manifest before outbox completion.

No worker has been connected to the live orchestrator and no staging queue job has been enqueued by this review. This is an intentional safety boundary, not a completed migration.


### Phase B.1 — fenced QC-to-Neon artifact processor (2026-12-04)

Added `pipeline/neon_qc_processor.py` and offline tests in `tests/test_neon_qc_processor.py`.

The new injected processor:
- accepts one already-claimed QueueRepository job and the worker's LeaseGuard;
- calls an injected `render_qc(job, guard)` callback, requiring `qc_passed=True`, a manifest bound to the exact job ID, QC evidence, and a non-empty local MP4;
- asserts the lease before render, after render, immediately before object storage, and after upload;
- stores the MP4 using the injected NeonArtifactStore content-addressed `put_file()`;
- returns only the manifest, QC evidence, artifact type, and complete artifact reference expected by `QueueRepository.complete()`;
- performs no Drive, YouTube, GitHub, CEO approval, or manifest publication side effect.

The processor is a composable worker boundary, not yet a production-ready end-to-end renderer: the existing synchronous orchestrator has not yet been extracted into the injected `render_qc` callback. It is not wired to a scheduled worker, no job was enqueued, and no object was uploaded to Neon. Offline tests cover successful artifact contract, QC rejection, manifest/job mismatch, and lease loss after render preventing storage. CI for the new commit must pass before this slice is accepted.


### Phase B.2 — extracted render/QC service and worker composition (2026-12-04)

Added:
- `pipeline/neon_render_qc.py`: Drive-free service for one queue job. It uses the existing research, script QA, video production, and technical QC components; binds the output manifest to the queue job ID; and returns the local video path plus QC evidence expected by the Neon QC artifact processor. It does not read Drive configuration or create Drive/GitHub/YouTube clients.
- `pipeline/produksi.py`: optional `before_effect` fence callback, invoked immediately before footage search/download, TTS synthesis, and FFmpeg render. Existing synchronous callers remain compatible because the callback is optional.
- `pipeline/neon_worker_runtime.py`: explicit composition of QueueRepository worker primitives, the Drive-free render/QC service, Neon QC processor, and injected artifact store. It claims at most one job per invocation. Database and object-storage clients are injected; import has no network side effects.
- Offline tests for the render/QC service and runtime composition.

Lease fencing now wraps each LLM router request (before and after), the media/TTS/render side effects, the overall render/QC boundary, and the artifact upload boundary. The existing synchronous CLI remains unchanged and does not use this worker path.

**Important recovery limitation:** the extracted renderer currently rejects a non-empty work directory rather than overwriting partial output. This is fail-closed, but it means crash recovery during research/render is not yet implemented. A durable per-stage checkpoint/recovery design and tests are required before automatic retry of interrupted renders. The runtime is a composable callable, not a deployed scheduler. No staging job was enqueued and no Neon object was uploaded in this phase.


### Phase B.3 — fail-closed staging render runtime (2026-12-04)

Added `pipeline/staging_render_runtime.py` as the staging-only composition root for
the render/QC worker. It requires explicit `KVP_ENABLE_STAGING_RENDER_WORKER=true`,
`KVP_RUNTIME_ENV=staging`, and `KVP_NEON_TARGET=staging`; pins the writable
Neon database hostname for branch `br-green-bread-bizztdvg`; and pins the
artifact bucket to private `kvp-staging-artifacts`. The worker identity and
lease/heartbeat values are validated before composition. It does not create a
scheduler, claim a job, upload an object, or contact Drive during construction.

Offline tests in `tests/test_staging_render_runtime.py` cover the explicit opt-in,
production-host rejection even under staging labels, wrong-bucket rejection,
and non-staging target rejection. The render runtime is separate from the
existing staging outbox/Drive runtime: activating one does not activate the
other.

**Validation:** staging render runtime guard tests are included in the successful latest branch CI suite. This confirms the offline configuration gates only; no staging environment variables were changed, no staging job was claimed, no Neon object was written, and no Drive upload was performed. Production remains untouched.


### Phase B.5 — checkpoint recovery for media/TTS stages (2026-12-04)

Added `pipeline/job_checkpoint.py` and optional checkpoint support to
`pipeline/produksi.py`. After research/script QA produces a job-bound script,
`pipeline/neon_render_qc.py` fingerprints the script, music selection, license
catalog, and font. A checkpoint with a different job ID or fingerprint is
rejected. Each scene stores the selected footage metadata and SHA-256/size
identities for downloaded footage and synthesized audio. On retry, a cached
file is reused only after re-hashing its bytes; missing or modified files are
regenerated. Checkpoint writes use fsync + atomic replace and are fenced by
`LeaseGuard.assert_active()`. FFmpeg output is rebuilt locally rather than
reusing a potentially truncated render.

Tests cover job/fingerprint binding, tamper detection, atomic/fenced writes, and
the prior fail-closed behavior for a work directory with partial files but no
checkpoint.

**Recovery guarantee and remaining limitation:** this reduces duplicate media
search/download and TTS work after the checkpoint has committed. A process
crash in the narrow interval after a provider successfully returns but before
its output identity is committed can still cause that provider operation to be
repeated; external providers do not expose a common idempotency key contract.
Research and script generation also remain at-least-once until their own
immutable output checkpoint is implemented. Therefore this is checkpointed
best-effort recovery, not an exactly-once guarantee. No production or staging
job has been executed.


### Phase B.5 — checkpoint riset dan skrip untuk retry worker

`pipeline/neon_render_qc.py` kini menyimpan research brief dan hasil skrip yang telah lolos Penjaga Fakta/QA ke checkpoint lokal terpisah yang terikat pada `job_id` dan fingerprint permintaan, katalog sumber, serta konfigurasi skrip.

- Retry dengan input identik dapat melewati panggilan LLM riset dan penulisan/QA; provider tidak perlu aktif jika kedua hasil sudah tersedia dan tervalidasi.
- Brief divalidasi ulang terhadap pilar dan ID sumber yang diizinkan. Skrip divalidasi ulang dengan `periksa_skrip`, checksum kanonik, dan skor QA 1–5 sebelum dipakai kembali.
- Checkpoint ditulis atomik dan setiap mutasi tetap lease-fenced. Checkpoint bukan bukti persetujuan CEO atau sumber otoritas publikasi.
- Jika proses mati setelah provider berhasil tetapi sebelum checkpoint tersimpan, panggilan provider masih dapat terulang. Karena itu jaminan tetap at-least-once, bukan exactly-once.
- Artefak render tanpa checkpoint render tetap ditolak; checkpoint preproduksi saja tidak membolehkan pemakaian ulang file render parsial.

Pengujian retry mencakup pemanggilan ulang riset/skrip yang dilewati dan render yang dibangun kembali. CI terbaru pada HEAD `abcba4f27c6480a18eaad247a43a57ace19c6cae` telah sukses; validasi ini tetap terbatas pada test suite offline/ephemeral CI.


### Phase B.6 — executable staging render entry point

- `pipeline/staging_render_cli.py` menyediakan perintah satu-kali `python -m pipeline.staging_render_cli --batch-id <batch-id>`.
- Entry point memanggil runtime staging yang mem-pin hostname Neon staging dan bucket `kvp-staging-artifacts`; flag opt-in tetap wajib. Import modul tidak melakukan claim, koneksi, atau upload.
- Output CLI hanya menampilkan status dan ID job/batch. Pesan exception mentah tidak dicetak agar detail provider/kredensial tidak bocor.
- Ini adalah runner satu-kali, belum scheduler/poller berkelanjutan. Penjadwalan otomatis baru boleh diaktifkan setelah strategi eksekusi staging dan izin operasi aktual disepakati; tidak ada worker yang dijalankan oleh perubahan kode ini.


### Phase B.7 — staging queue intake

- `pipeline/staging_queue_runtime.py` hanya membangun QueueRepository jika `KVP_RUNTIME_ENV=staging`, `KVP_NEON_TARGET=staging`, `KVP_ENABLE_STAGING_QUEUE_WRITE=true`, dan hostname DSN cocok persis dengan endpoint staging yang dipatok.
- Batch dapat disiapkan dari JSON dan dimasukkan dengan `python -m pipeline.staging_queue_cli --file batch.json`. Batas batch tetap mengikuti kontrak QueueRepository (maksimal tiga job).
- CLI hanya mengeluarkan batch ID, job ID, dan status; exception mentah tidak ditampilkan. CLI belum dijalankan terhadap Neon sehingga tidak ada record staging baru yang dibuat.
- Intake CLI ini adalah jalur staging awal, belum menggantikan endpoint/dashboard produksi. Aktivasi write tetap opt-in eksplisit dan tidak menerima DSN atau target database dari argumen CLI.


### Audit status terkini — 2026-12-04 (HEAD abcba4f)

- `QueueRepository.complete()` → `production_artifacts` + `production_outbox` adalah satu transaksi; outbox worker mengklaim event secara terpisah. Jangan menyatakan bahwa outbox worker perlu mengklaim ulang job berstatus `qc_passed`.
- `claim_outbox_next()`, `heartbeat_outbox()`, `complete_drive_handoff()`, dan `fail_outbox()` sudah tersedia. Handoff sukses menandai event delivered dan memindahkan job ke `waiting_ceo` dengan fencing/lease.
- Jalur staging tersedia sebagai tiga operasi eksplisit: queue intake (`staging_queue_cli`), render/QC satu kali (`staging_render_cli`), dan Drive outbox satu kali (`run_staging_once`). Ketiganya belum diorkestrasi oleh satu runner/scheduler dan belum dijalankan terhadap layanan staging live.
- Latest CI pada HEAD `abcba4f27c6480a18eaad247a43a57ace19c6cae` sukses untuk push/PR QueueRepository PostgreSQL acceptance, Safe End-to-End Regression, Drive Bridge, Dashboard/CEO Authentication, dan Neon Auth staging security.
- Batasan pemulihan tetap at-least-once untuk celah antara keberhasilan provider eksternal dan commit checkpoint; bukan exactly-once. Penjadwalan/polling otomatis belum diaktifkan.
- Tidak ada Neon migration, staging job intake/claim, object upload, Drive/YouTube upload, perubahan produksi, merge, atau deployment dalam checkpoint ini.


### Phase B.8 — staging lifecycle runner composition (2026-12-04)

- Added `pipeline/staging_lifecycle_runtime.py` as an explicit, inert-on-import composition root. It optionally creates a staging batch through the existing queue runtime, then invokes at most one render/QC job and at most one `drive_review_handoff` outbox event.
- Existing-batch mode requires a non-empty `batch_id`; intake mode requires an object with a `jobs` list and obtains the canonical batch ID from `QueueRepository.create_batch()`. Supplying both modes is rejected.
- The same injected repository, artifact store, and Drive adapter are passed to the relevant phases. Each phase still delegates target validation and opt-in enforcement to its existing staging runtime. Render failure stops the invocation before the Drive outbox phase.
- Added `tests/test_staging_lifecycle_runtime.py` for phase ordering, dependency reuse, intake propagation, invalid/ambiguous input, and fail-fast behavior. Added the new runtime/test paths and test module to `.github/workflows/neon-queue-offline-tests.yml`.
- Acceptance workflow run #198 for commit `49838e252581af98cd83baeb3ea3e9d4abc1df8b` completed successfully, including the queue/PostgreSQL/orchestration regression test step. The subsequent documentation-only commit does not itself have a new acceptance run.
- Vercel status on these commits reports deployment rate limiting (retry in 24 hours); this is separate from Python acceptance and no deployment retry was attempted.
- This composition is a bounded one-shot runner, not a scheduler or continuous poller. It does not change the production orchestrator. No staging live workflow was dispatched and no Neon, Object Storage, Drive, YouTube, production, merge, or deployment action was performed.


### Phase B.9 — fake end-to-end lifecycle acceptance (2026-12-04)

- Expanded `tests/test_staging_lifecycle_runtime.py` with a full offline execution of intake → render/QC → artifact persistence → outbox claim → Drive video/manifest upload → handoff receipt commit.
- The test uses a fake QueueRepository, in-memory artifact store, temporary MP4, injected render/QC callback, and fake Drive adapter. It exercises the actual staging lifecycle, render worker, QC processor, outbox worker, and Drive handoff processor code paths while patching staging environment values to the pinned staging identity; no network adapter is constructed because all external dependencies are injected.
- The test asserts the batch ID, QC artifact metadata, two deterministic Drive filenames, delivered outbox receipt, and absence of job/outbox failures.
- Neon QueueRepository PostgreSQL acceptance workflow run #202 for commit `8c5213e8b81cc6c33e7fbfc37e28a72a0d6be545` completed successfully. The combined queue/PostgreSQL/orchestration test command passed.
- This remains a fake-based offline integration test, not a live staging smoke test. No Neon migration, staging database access, Object Storage upload, real Drive upload, YouTube publication, production change, merge, or deployment was performed.


### Phase B.10 — outbox retry after external success / receipt commit failure (2026-12-04)

- Added `test_receipt_commit_failure_retries_without_duplicate_external_side_effect` to `tests/test_outbox_worker.py`.
- The test models the critical ambiguous outcome: Drive-side idempotent write succeeds, but the PostgreSQL receipt commit acknowledgement is lost. A later worker invocation reclaims the same event and repeats the processor; the stable external idempotency key resolves to the existing file, and only one external object plus one successful receipt is observed.
- Existing `tests/test_outbox_drive.py` already covers partial pair upload (video succeeds, manifest fails) and confirms a retry reuses the original video file before completing the manifest upload.
- Acceptance run #207 was triggered for test commit `1e6d0482293639f4cbf3b344984cc7f98242eb16`; it was still in progress when this note was written. An earlier superseded run #206 was cancelled by workflow concurrency after a subsequent branch commit; its test step was skipped, not failed.
- The pull-request path filter was also updated to include the lifecycle runtime and lifecycle test, ensuring these changes are validated for PR events.
- No Neon/Drive live operations, migration, production change, merge, or deployment was performed.


### Phase B.11 — Drive Bridge pending-upload recovery boundary (2026-12-04)

- Audited `apps-script/drive-bridge/Code.gs` and `tests/test_drive_bridge_script.js`.
- The Bridge reserves `KVP_UPLOAD_PENDING_<idempotency_key>` under a script lock before opening a resumable upload session. A retry first searches the waiting folder for a completed file with the same appProperties idempotency key and validates name, MIME, size, SHA-256, and MD5. A matching file is reused; conflicting or duplicate matches fail closed.
- If no completed file exists but a pending reservation remains, Bridge rejects automatic retry with an explicit pending/reconciliation error instead of creating another resumable session. This protects against duplicate files but can require operator intervention after a process crash or lost session response.
- A verified `complete_upload` call clears the reservation. If a complete matching Drive file exists, reconciliation can call `complete_upload` with the verified file ID; if no completed file exists, do not blindly delete the reservation or rotate the idempotency key. First reconcile whether an in-flight resumable session or partial upload remains.
- Existing Node tests cover reservation-before-session, rejection of duplicate session creation while pending, clearing only after verified completion, reuse of an existing matching file, and rejection of metadata conflicts.
- This is a deliberate fail-closed recovery boundary, not exactly-once delivery. Current automation safely retries completed uploads and pauses ambiguous incomplete sessions for controlled reconciliation.


### Phase B.12 — non-mutating pending-upload reconciliation (2026-12-04)

- Added the signed Apps Script action `inspect_upload`. It reads the pending ScriptProperty and searches the configured Menunggu-Review folder by the exact idempotency key. It compares expected name, MIME, size, SHA-256/MD5 appProperties, actual Drive MD5, folder membership, and trash state. For a single metadata-matching completed file, the staging CLI downloads it to a temporary local directory and computes SHA-256 plus MD5 over the actual bytes before marking content verified. It never deletes a reservation, creates an upload session, or changes a Drive file.
- Statuses distinguish: `verified_completed_pending`, `duplicate_conflict`, `completed_file_conflict_or_unreserved`, `pending_no_completed_file_session_unknown`, `no_reservation_no_completed_file`, and `reservation_metadata_invalid`.
- At the time Phase B.12 was implemented, the Bridge did not persist resumable session identity. Phase B.13 below adds server-side session persistence and a non-mutating status probe; a reservation created before that change, or interrupted before its session URL was persisted, remains `not_recorded` and requires manual review.
- Added `DriveAppsScript.inspect_upload()` and the staging-gated non-mutating reconciliation command `python tools/reconcile_drive_upload.py --idempotency-key <64-char-key>`. The command requires `KVP_RUNTIME_ENV=staging`, explicit `KVP_ENABLE_STAGING_DRIVE_RECONCILIATION=true`, and a separately configured staging Bridge URL/secret. It emits an audit timestamp and explicitly reports that no file/reservation mutation or cleanup occurred; Phase B.13 may send a zero-byte status-probe request to the stored resumable session.
- Offline tests cover pending/no-file, matching completed file, duplicate matches, client request signing, invalid key rejection, and CLI syntax validation. The Apps Script deployment itself is not changed by repository commits; this action remains unavailable on the deployed Bridge until a separately approved Apps Script deployment.
- No live Drive inspection, reservation cleanup, resumable-session operation, Neon operation, production change, merge, or deployment was performed.


### Phase B.13 — resumable session status persistence and probe (2026-12-04)

- The Bridge now persists the resumable session URL in a separate Script Property `KVP_UPLOAD_SESSION_<idempotency_key>` immediately after Google returns the session Location header. The URL is a bearer credential: it is never included in `inspect_upload` output or audit reports.
- `inspect_upload` probes the stored session using the Drive resumable protocol status query (`PUT` with `Content-Range: bytes */<total>` and zero content length). It classifies HTTP 308 as active and returns the next byte offset from the Range header; 200/201 as completed; 404/410 as expired; all other responses/network failures as unknown. The session URL itself is not exposed.
- A successful `complete_upload` clears both the pending reservation and its stored session reference. An expired/unknown session does not clear either property. A missing session property remains `not_recorded`, which covers a process crash after Google created the session but before the Bridge persisted the returned Location header.
- Offline Apps Script VM tests now model an active session at offset zero, an active partially-uploaded session, and an expired session. They assert that the session URL is not exposed and that the reservation/session metadata are not deleted by inspection.
- **Recovery boundary:** this phase detects session progress but does not yet resume or replace a session automatically. Active sessions remain eligible for a separately implemented offset-aware resume path; expired sessions require a guarded replacement flow only after the Bridge has positively confirmed 404/410 and rechecked that no completed file exists. Unknown/not-recorded states remain manual-review only.
- No live Drive session was probed, no upload bytes were sent, no reservation was cleared, and no Apps Script deployment was performed.


### Phase B.14 — guarded resumable-session release

The Drive Bridge now exposes a narrowly scoped `resume_upload` action for a previously reserved idempotency key:

- It requires both the durable pending reservation and the separately stored resumable session reference.
- Under the Script Lock, it probes Google immediately before deciding whether to release the bearer session URL.
- The URL is returned only when Google positively reports HTTP 308 (active) and the server-confirmed next offset is within the unfinished byte range.
- Expired (404/410), completed (200/201), unknown, malformed, or unrecorded sessions fail closed and do not disclose the session URL. No replacement session is created and no reservation is cleared.
- The Python `DriveAppsScript.resume_upload()` validates the key, HTTPS URL, session identity, size, and offset before returning the session details.

Offline coverage now includes active-only URL release, expired/unknown rejection, HTTPS and offset validation, and retained reservations. This is a session-discovery primitive only: the chunked uploader, server-acknowledged offset loop, timeout re-probing, and final receipt flow are not yet implemented. A live bearer URL is returned to the trusted Python caller only after the active probe; protect process logs and memory accordingly.

**Validation boundary:** the new changes are committed on the feature branch. GitHub Actions validation must be observed for the exact resulting commit before claiming tests passed. No Apps Script deployment, Drive upload/probe, Neon SQL, merge, or production deployment was performed.


### Phase B.15 — offset-aware chunked resume uploader

The Python Drive adapter now includes an explicit `resume_unggah()` path for an already-reserved upload:

- It recomputes the local file's SHA-256/MD5 and stable idempotency key, then requires the Bridge's reservation metadata to match the local filename, MIME type, size, and checksums before sending bytes.
- It sends resumable chunks (default 8 MiB; configurable only in 256 KiB multiples) with explicit `Content-Range` and `Content-Length`.
- On HTTP 308 it advances only to the byte offset acknowledged by Google's `Range` header. A missing/non-advancing/invalid acknowledgement fails closed.
- On ambiguous network exceptions it probes the Bridge again and continues from Google's newly confirmed offset; it never guesses how many bytes arrived and never creates a replacement session.
- If the final chunk may have completed but its response was lost, the adapter inspects the reservation, downloads the unique matching Drive file, verifies actual SHA-256 and MD5 against the local artifact, and only then asks the Bridge to commit the completion receipt.
- Expired sessions remain blocked with their reservation intact. Automatic session replacement is still intentionally absent.

Offline Python tests cover chunk boundaries, 308 offset acknowledgement, and timeout followed by a fresh server-side offset probe. The Apps Script Bridge active-only URL-release tests remain part of the same workflow.

**Remaining validation:** observe GitHub Actions for the exact chunk-uploader test commit. This uploader has not been used against the live Drive Bridge. Apps Script deployment, live Drive probe/upload, Neon SQL, merge, and production deployment remain out of scope.


**Retry-entry integration and bounded recovery:** the existing `unggah()` entry point now detects only the Bridge's explicit pending-reservation response and routes that retry into `resume_unggah()`. It does not retry a new session. Repeated ambiguous timeouts with no server-confirmed progress are bounded to five probes; a backward offset or repeated no-progress state stops with the reservation intact. Additional offline tests cover the standard retry entry point, lost-final-response byte verification, expired/unknown fail-closed behavior, and the no-progress bound.


### Phase B.16 — lease fencing at every Drive mutation

An end-to-end lease audit found that the outbox processor asserted its lease before calling the Drive adapter, but the chunked resume path could issue several HTTP PUT requests without checking whether the outbox lease had since been lost.

The Drive adapter contract now accepts an optional lease guard and checks it:
- immediately before creating a resumable upload reservation/session;
- immediately before the initial upload PUT;
- immediately before each resumed chunk PUT;
- immediately before committing `complete_upload` after a successful upload;
- immediately before committing a recovered completed-file receipt.

The outbox Drive processor passes the same guard into both video and review-manifest uploads. The legacy Google Drive adapter also accepts the optional guard and checks it immediately before its create mutation. Tests verify that the guard reaches both outbox writes and that losing the lease between chunks prevents the next chunk from being sent. Staging fake adapters were updated to the same interface.

**Validation history:** the first CI run after this change exposed stale fake-adapter signatures and two incorrect expectations in older resume tests. Those were corrected. Test Drive Bridge run #199 subsequently passed, including the new lease-before-each-chunk test and the outbox Drive unit suite. The broader PostgreSQL acceptance workflow is being rechecked after updating the staging fakes; its earlier run failed only because those fakes rejected the new `guard` keyword. No live Drive operation, Apps Script deployment, Neon migration, merge, or production deployment occurred.


### Phase B.17 — resumable bearer URL origin validation

A security review of the resume flow found that checking only the `https://` prefix was too permissive for a URL that receives video bytes and acts as a bearer credential. The adapter now accepts resumable session URLs only when they use HTTPS, the exact `www.googleapis.com` host, the expected Drive upload path, no embedded username/password, no nonstandard port, and no fragment. Upload requests disable HTTP redirects so a session URL cannot redirect file bytes to an unrelated origin.

Offline coverage includes rejection of an HTTPS URL on an untrusted host. The Drive Bridge workflow's Python test stage and the PostgreSQL acceptance suite passed on the current implementation commit; the Apps Script VM portion of the Drive workflow and the broader Safe End-to-End Regression workflow are still being observed.


### Phase B.18 — receipt requires an active reservation

A final Bridge contract review found that `complete_upload` verified the Drive file's idempotency metadata and checksums, but treated the pending reservation as optional. It now fails closed unless the reservation exists, parses correctly, and matches the final file name, MIME type, size, SHA-256, and MD5 before clearing either the pending reservation or stored session reference.

An Apps Script VM test verifies that a file with matching appProperties cannot be certified or used to clear state when no pending reservation exists. The normal successful path and existing-file reuse path remain separate: the latter is reconciled by `create_upload` and does not need a second completion receipt.

**Validation:** Test Drive Bridge #216 passed, including Python adapter tests, CLI syntax, and Apps Script VM contract tests for the required reservation. No live Drive operation or Apps Script deployment was performed.


### Phase B.16 — Google resumable-session URL allowlist

A security review found that the Apps Script session probe previously accepted any HTTPS URL from Script Properties before attaching the script's Google OAuth bearer token. A corrupted or tampered session property could therefore have caused credential disclosure to an arbitrary HTTPS host.

The Bridge now validates the session URL **before every probe** (including probes reached through `inspect_upload`), accepts only the canonical Google Drive resumable endpoint, and disables HTTP redirect following on OAuth-authenticated probes:

`https://www.googleapis.com/upload/drive/vN/files[?query]`

The validator rejects alternate hosts, ports, paths, userinfo, fragments, and whitespace. Invalid stored session URLs are classified as unknown by inspection and cannot be returned by `resume_upload`. The Python adapter independently retains its HTTPS/host/path validation as a second boundary.

Apps Script VM regression coverage mutates the stored session property to an attacker-controlled HTTPS URL and verifies that neither `inspect_upload` nor `resume_upload` causes a fetch to that host or discloses the URL. The existing active-session release test now uses the canonical Google Drive URL.

**Validation:** GitHub Actions **Test Drive Bridge #230** (`47377217968`) completed successfully for code/test commit `d5bdf3e764fa87cb67c8a2842edf4fbac1af2ed9`; the Apps Script VM tests, Python Drive adapter tests, and reconciliation CLI syntax check all passed. Neon Auth staging security run #488 (`47377218115`) also passed. The earlier run #224 exposed only a test assertion that counted the expected Drive metadata lookup as an unsafe session fetch; the assertion was corrected, then #230 passed. No Apps Script deployment, live Drive request, Neon SQL, merge, or production deployment was performed.

### Phase B.19 — strict validation of resumable-session offsets

A final review of the Google 308 probe found that any unrecognized `Range` header was being treated like an empty acknowledgement (offset zero). That was fail-closed with respect to data loss, but it could misclassify a malformed or out-of-range server response as a resumable active session and release the bearer upload URL.

The probe now distinguishes the two valid 308 cases:
- no `Range` header means Google has acknowledged zero bytes;
- a `Range` header must exactly match `bytes=0-N`, where the resulting next offset is a safe integer strictly below the declared total size.

Malformed ranges, non-zero starts, unsafe integers, and acknowledgements equal to or beyond the total size are classified as `unknown`. `resume_upload` therefore withholds the session URL and leaves the reservation intact.

Apps Script VM tests cover malformed range syntax, non-zero starts, and an acknowledgement at the total size. The test workflow was triggered for commit `b79a49dcf6960ea3eddf4b4eb8f7d1956269e4c0`; its result must be checked before this phase is considered CI-validated. This change is offline-only; no live Drive probe/upload, Apps Script deployment, Neon SQL, merge, or production deployment occurred.

### Phase B.20 — reclaimed outbox lease fencing regression

The outbox repository already enforces the lease owner, fencing token, processing state, and unexpired lease in heartbeat/fail operations, and checks the same ownership contract under row lock before receipt commit. The PostgreSQL acceptance suite already covered recovery of an expired lease and rejection of the old worker's receipt before reclaim. This phase extends that scenario: after a new worker reclaims the event with a higher fencing token, the previous worker must be rejected by heartbeat, fail, and complete operations. The test also verifies that the new worker's processing state, owner, and token remain unchanged.

The delivered-receipt replay path remains an idempotent read/no-op only when the stored receipt exactly matches; a conflicting receipt remains an idempotency conflict. It does not write or change ownership. Validation is pending the PostgreSQL offline acceptance workflow for the latest branch commit. No live Neon migration, staging smoke dispatch, Drive operation, merge, or production deployment is authorized or performed.

### Phase B.21 — strict client-side validation of Drive 308 acknowledgements

A follow-up review of the Python resumable uploader found that its Range parser used a prefix match. A response such as `bytes=0-262143trailing` could therefore be accepted as an acknowledgement for byte 262143 even though the complete header was malformed. The Apps Script probe already rejects malformed ranges, but the Python uploader must enforce the same strict boundary independently.

The adapter now uses a full-string match for the exact `bytes=0-N` form. Any suffix, prefix, or malformed syntax is rejected before another chunk is sent or a completion receipt is requested. A regression test supplies a syntactically invalid 308 response and asserts that only the first request occurs and no Bridge completion call is made.

**Validation:** Code and regression test are committed to the feature branch. GitHub Actions Test Drive Bridge and related PR checks are still failing before runner allocation (runner ID 0, no steps); therefore this phase is not yet CI-validated. No live Drive request, Apps Script deployment, Neon SQL, merge, or production deployment occurred.
