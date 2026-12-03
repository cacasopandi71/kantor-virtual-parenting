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

The PostgreSQL acceptance suite is not a substitute for a migration runner,
Neon provisioning, or production cutover approval.
