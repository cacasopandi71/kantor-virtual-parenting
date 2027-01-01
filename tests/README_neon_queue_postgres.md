# QueueRepository v1 — PostgreSQL acceptance tests

File test: `tests/test_neon_queue_postgres.py`

## Safety model

- Tests are opt-in. Without `QUEUE_REPOSITORY_TEST_DSN`, the PostgreSQL
  acceptance class is skipped; the offline DSN-safety tests still run.
- The DSN must explicitly use `localhost`, `127.0.0.1`, `::1`, or a
  Unix-socket directory.
- The database name must be `queue_repository_test` or begin with
  `queue_repository_test_`.
- A unique schema named `qr_acceptance_<random>` is created inside that
  already-existing database. The migration is applied only in that schema.
- Teardown drops only that unique schema. No database is created or dropped.
- Neon, remote PostgreSQL, production, and any database without the test-only
  name prefix are rejected before a connection is opened.

## Compatibility and revision policy

QueueRepository v1 is not a drop-in replacement for the legacy `QueueStore`
method signatures. PostgreSQL operations require explicit batch identity and,
for worker-owned transitions, worker identity plus a fencing token. Callers
must be adapted before any cutover.

The legacy `QueueStore` increments its file-level `revision` on every write.
QueueRepository v1 intentionally gives `production_batches.revision` a
different scope: it represents logical batch-level changes/imports. Per-job
claim, heartbeat, completion, retry, and CEO transitions are tracked by each
job's `version` and audit/attempt records; they do not increment batch
revision. The acceptance suite asserts this behavior. Do not use the batch
revision as a drop-in compare-and-swap token for the legacy file store.

The current orchestrator runs its production stages directly and does not
instantiate either queue implementation. A QueueRepository cutover therefore
requires an explicit integration design and caller-level tests; it is not
completed by provisioning the database or applying the schema.

## Run

Install the repository dependencies, then point the test to an existing,
disposable local PostgreSQL 15+ test database:

```bash
export QUEUE_REPOSITORY_TEST_DSN='postgresql://USER:PASSWORD@127.0.0.1:5432/queue_repository_test_local'
python -m unittest tests.test_neon_queue_postgres -v
```

Run the ordinary offline adapter tests separately:

```bash
python -m unittest tests.test_neon_queue -v
```

Do not use a Neon connection string or any shared/production database.

## Acceptance coverage

- Migration application and migration ledger row.
- Create/read, claim, heartbeat, complete, idempotent completion, CEO submission
  and decision, including audit and decision records.
- Retry exhaustion and attempt outcome parity.
- Stale lease recovery and stale worker rejection.
- Concurrent claimers preserving one active job per batch.
- Deferred cross-table invariant failures and transaction rollback.
- Rollback of the adapter's job update when exactly-one attempt closure fails.
- Empty batch rejection and immutable batch/job identities.
- Atomic QC artifact registration plus deterministic Drive handoff outbox insertion.
- Outbox claim, heartbeat, retry, stale-lease recovery, fencing, and atomic transition to `waiting_ceo`.
- Handoff receipt idempotency/conflict checks; handoff never creates CEO approval.
- Offline outbox worker lifecycle: heartbeat, retry, no-event behavior, and stale-lease fail-closed handling.
- Offline Drive handoff processor: ArtifactRef download/checksum verification, two-step video/JSON upload, lease assertions, and retry after partial upload.

The PostgreSQL acceptance suite is not a substitute for a migration runner,
Neon provisioning, or production cutover approval.

### Staging outbox runtime composition

`tests.test_staging_outbox_runtime` checks that the composition root requires
explicit staging runtime and Neon-target attestations, an explicit handoff enable
flag, and the staging-only artifact bucket. The factory is dependency-injectable
and does not perform database or Drive requests. `run_staging_once` claims only
`drive_review_handoff` events; a real invocation can upload to Drive and must
therefore be separately enabled and reviewed before use.
