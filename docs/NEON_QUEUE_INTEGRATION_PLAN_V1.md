# QueueRepository v1 — staged integration plan

Status: design only; no production workflow or database cutover is authorized by this document.

## 1. Current baseline

- pipeline/queue.py implements the legacy single-host JSON QueueStore.
- pipeline/neon_queue.py implements a PostgreSQL QueueRepository with explicit batch IDs, worker IDs, leases, fencing tokens, attempts, audit records, and CEO decision records.
- pipeline/orchestrator.py currently executes research, script review, video production, technical QC, Drive review upload, and manifest persistence synchronously. It does not instantiate either queue implementation.
- QueueRepository v1 is therefore not yet wired into the production pipeline. Passing its database acceptance suite does not establish end-to-end workflow compatibility.
- PostgreSQL acceptance currently runs against an ephemeral PostgreSQL service in GitHub Actions. No Neon migration is implied.

## 2. Recommended target boundary

Introduce a queue-aware worker boundary around one production job, not around a whole batch and not around a long-lived GitHub Actions run.

A queued job payload should preserve the legacy input contract:
- topic (required non-empty string)
- pillar (string; defaults to empty)
- age (non-empty string; defaults to 2-5 tahun)
- stable job_id and batch_id

The worker should call a refactored, resumable per-job orchestration function. The current _jalankan() is monolithic and includes research, generation, rendering, QC, Drive upload, and manifest persistence; it should not simply be placed behind claim_next() without first designing lease heartbeats, cancellation, restart checkpoints, and side-effect idempotency.

## 3. Lifecycle mapping

| Pipeline milestone | Queue state / operation | Required condition |
|---|---|---|
| Job accepted | queued via create_batch() | Validate inputs and persist stable IDs |
| Worker starts | processing via claim_next() | Unique worker identity; retain returned fencing token |
| Long-running work | heartbeat() | Renew lease before expiry; stale worker must stop mutating outputs |
| Recoverable stage error | retry_pending via fail() | Retry policy and attempt count remain authoritative in repository |
| Terminal processing error | failed via fail() | Retry budget exhausted |
| Render and technical QC complete | qc_passed via complete() | Persist output references and QC evidence in result |
| Drive review handoff complete | waiting_ceo via submit_for_ceo() | Only after Drive upload and manifest are durably recorded |
| CEO decision | approved / rejected via decide_ceo() | Authenticated CEO identity and idempotent decision ID |

Important: the current pipeline's successful complete boundary is not yet agreed. QueueRepository's complete() sets qc_passed, while the current synchronous orchestrator uploads the artifact to Drive review after QC. Integration must decide whether qc_passed means “technical artifact ready” (recommended) and make Drive handoff a separately recoverable operation, or whether it should remain a single worker operation and call complete() only after Drive upload. Do not silently mix these meanings.

## 4. Approval authority — unresolved design gate

The existing product flow uses Drive review/reconciliation and CEO approval before YouTube publishing. QueueRepository also has production_ceo_decisions and decide_ceo().

Before enabling decide_ceo() in the application, choose exactly one authoritative approval record and define synchronization:
1. Drive remains authoritative: Neon records an immutable mirrored decision; webhook/reconciliation must be idempotent and verify the CEO actor and source decision.
2. Neon becomes authoritative: the CEO dashboard records the decision in Neon first, then reconciliation updates Drive; YouTube publishing must consume the Neon-approved state.

Do not allow independent approval decisions in both systems. Do not permit a job to become publishable merely because its production job is qc_passed or waiting_ceo. The YouTube publisher must continue requiring the existing CEO approval gate until a separately reviewed change proves equivalent or stronger enforcement.

## 5. Required implementation phases

### Phase A — pure orchestration extraction (no database dependency)
- Extract a per-job function from _jalankan() with explicit inputs and structured outputs.
- Preserve current CLI behavior by having the CLI call the extracted function.
- Separate research/script/render/QC from Drive handoff and manifest persistence where practical.
- Add regression tests proving output/manifest shape, activity lifecycle, and failure behavior remain compatible.
- Ensure repeated invocation with the same job ID cannot duplicate Drive uploads or overwrite a different artifact; introduce deterministic idempotency keys for external side effects.

### Phase B — worker lifecycle (repository interface injected)
- Define a small repository protocol used by the worker; do not import Neon configuration into business-stage modules.
- Add worker identity, configurable lease duration, heartbeat interval shorter than the lease, and graceful shutdown.
- A worker that loses its lease/fencing token must not persist manifests, upload to Drive, or publish.
- Persist checkpoints/output references before moving to the next side-effecting stage.
- Add tests for lease expiry during render, heartbeat failure, process restart, duplicate delivery, and stale worker side-effect prevention.

### Phase C — staging adapter integration
- Use only a dedicated staging database and an explicitly approved migration.
- Seed synthetic batches and run at least two concurrent workers.
- Verify one active job per batch, bounded retries, global stale recovery, idempotent Drive handoff, audit completeness, and CEO decision synchronization.
- Keep existing production queue and publisher untouched.
- Add staging-only feature flag and prove it cannot be enabled in production accidentally.

### Phase D — controlled cutover proposal
- Produce a migration/rollback runbook, data reconciliation plan, monitoring and alert thresholds, and an explicit cutover diff.
- Compare legacy JSON queue and Neon state during a shadow period before any authority switch.
- Require separate approval for external SQL migration, production data changes, merge, and deployment.

## 6. Acceptance gates before staging worker integration

- [ ] The exact meaning of qc_passed and the Drive handoff boundary is approved.
- [ ] One source of truth for CEO approval is selected.
- [ ] Per-job orchestration is resumable and side-effect idempotent.
- [ ] Worker lease/heartbeat/fencing behavior is tested under concurrent execution and process failure.
- [ ] Existing YouTube CEO approval guard remains intact.
- [ ] Staging secrets and connection strings are isolated from production.
- [ ] A separate explicit approval is received before running the Neon migration.

## 7. Explicitly out of scope

This plan does not run SQL, apply migrations/neon/0001_queue_repository_v1.sql to Neon, change production authentication, alter the existing Drive/YouTube approval policy, merge the feature branch, or deploy to production.
