-- QueueRepository v1 — PostgreSQL schema
-- PostgreSQL 15+. Apply only after explicit database provisioning approval.
-- This migration defines schema; it does not connect to or modify any database.

BEGIN;

CREATE TABLE IF NOT EXISTS production_batches (
    batch_id TEXT PRIMARY KEY,
    schema_version SMALLINT NOT NULL DEFAULT 1 CHECK (schema_version = 1),
    revision BIGINT NOT NULL DEFAULT 0 CHECK (revision >= 0),
    max_jobs SMALLINT NOT NULL CHECK (max_jobs BETWEEN 1 AND 3),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    source_revision BIGINT CHECK (source_revision IS NULL OR source_revision >= 0),
    imported_at TIMESTAMPTZ,
    import_source TEXT,
    CHECK ((imported_at IS NULL) = (import_source IS NULL))
);

CREATE TABLE IF NOT EXISTS production_jobs (
    batch_id TEXT NOT NULL,
    job_id TEXT NOT NULL,
    ordinal SMALLINT NOT NULL CHECK (ordinal BETWEEN 0 AND 2),
    topic TEXT NOT NULL CHECK (length(btrim(topic)) > 0),
    pillar TEXT NOT NULL DEFAULT '',
    age TEXT NOT NULL CHECK (length(btrim(age)) > 0),
    status TEXT NOT NULL DEFAULT 'queued'
        CHECK (status IN ('queued','processing','retry_pending','qc_passed',
                          'waiting_ceo','approved','rejected','failed')),
    attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    max_retries INTEGER NOT NULL DEFAULT 2 CHECK (max_retries >= 0),
    started_at TIMESTAMPTZ,
    attempt_started_at TIMESTAMPTZ,
    finished_at TIMESTAMPTZ,
    last_error TEXT CHECK (last_error IS NULL OR length(last_error) <= 1000),
    result JSONB CHECK (result IS NULL OR jsonb_typeof(result) = 'object'),
    worker_id TEXT,
    fencing_token BIGINT NOT NULL DEFAULT 0 CHECK (fencing_token >= 0),
    heartbeat_at TIMESTAMPTZ,
    lease_expires_at TIMESTAMPTZ,
    version BIGINT NOT NULL DEFAULT 0 CHECK (version >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (batch_id, job_id),
    UNIQUE (batch_id, ordinal),
    FOREIGN KEY (batch_id) REFERENCES production_batches(batch_id) ON DELETE RESTRICT,
    CHECK (
      (status = 'processing'
       AND worker_id IS NOT NULL AND length(btrim(worker_id)) > 0
       AND lease_expires_at IS NOT NULL
       AND heartbeat_at IS NOT NULL
       AND attempt_started_at IS NOT NULL)
      OR
      (status <> 'processing'
       AND worker_id IS NULL AND lease_expires_at IS NULL)
    ),
    CHECK (attempts <= max_retries + 1 OR status IN ('failed','approved','rejected','qc_passed','waiting_ceo'))
);

-- Enforce at most one active job per batch independently of application locks.
CREATE UNIQUE INDEX IF NOT EXISTS uq_production_jobs_one_processing_per_batch
    ON production_jobs(batch_id) WHERE status = 'processing';

CREATE INDEX IF NOT EXISTS ix_production_jobs_claim
    ON production_jobs(batch_id, ordinal)
    WHERE status IN ('queued','retry_pending');

CREATE INDEX IF NOT EXISTS ix_production_jobs_status_updated
    ON production_jobs(status, updated_at DESC);

CREATE INDEX IF NOT EXISTS ix_production_jobs_expired_lease
    ON production_jobs(lease_expires_at)
    WHERE status = 'processing';

CREATE TABLE IF NOT EXISTS production_attempts (
    attempt_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    batch_id TEXT NOT NULL,
    job_id TEXT NOT NULL,
    attempt_no INTEGER NOT NULL CHECK (attempt_no >= 1),
    worker_id TEXT NOT NULL,
    fencing_token BIGINT NOT NULL CHECK (fencing_token > 0),
    started_at TIMESTAMPTZ NOT NULL,
    finished_at TIMESTAMPTZ,
    outcome TEXT CHECK (outcome IS NULL OR outcome IN ('succeeded','retry_pending','failed','lease_expired')),
    error TEXT CHECK (error IS NULL OR length(error) <= 1000),
    UNIQUE (batch_id, job_id, attempt_no),
    FOREIGN KEY (batch_id, job_id)
        REFERENCES production_jobs(batch_id, job_id) ON DELETE RESTRICT,
    CHECK (finished_at IS NULL OR finished_at >= started_at)
);

CREATE INDEX IF NOT EXISTS ix_production_attempts_job
    ON production_attempts(batch_id, job_id, attempt_no DESC);

CREATE TABLE IF NOT EXISTS production_audit_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    batch_id TEXT NOT NULL,
    job_id TEXT NOT NULL,
    event_type TEXT NOT NULL CHECK (length(btrim(event_type)) > 0),
    from_status TEXT,
    to_status TEXT,
    actor_type TEXT NOT NULL CHECK (actor_type IN ('system','worker','ceo','migration')),
    actor_id TEXT,
    decision_id TEXT,
    reason TEXT,
    payload JSONB NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(payload) = 'object'),
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    FOREIGN KEY (batch_id, job_id)
        REFERENCES production_jobs(batch_id, job_id) ON DELETE RESTRICT,
    CHECK (from_status IS NULL OR from_status IN ('queued','processing','retry_pending','qc_passed','waiting_ceo','approved','rejected','failed')),
    CHECK (to_status IS NULL OR to_status IN ('queued','processing','retry_pending','qc_passed','waiting_ceo','approved','rejected','failed'))
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_production_audit_decision_id
    ON production_audit_events(decision_id) WHERE decision_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS ix_production_audit_job_time
    ON production_audit_events(batch_id, job_id, occurred_at DESC);

CREATE TABLE IF NOT EXISTS production_ceo_decisions (
    decision_id TEXT PRIMARY KEY,
    batch_id TEXT NOT NULL,
    job_id TEXT NOT NULL,
    actor_id TEXT NOT NULL CHECK (length(btrim(actor_id)) > 0),
    approved BOOLEAN NOT NULL,
    reason TEXT,
    decided_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (batch_id, job_id),
    FOREIGN KEY (batch_id, job_id)
        REFERENCES production_jobs(batch_id, job_id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS production_outbox (
    outbox_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_key TEXT NOT NULL UNIQUE,
    batch_id TEXT NOT NULL,
    job_id TEXT NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL CHECK (jsonb_typeof(payload) = 'object'),
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending','processing','delivered','failed')),
    attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    available_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    locked_by TEXT,
    lease_expires_at TIMESTAMPTZ,
    delivered_at TIMESTAMPTZ,
    last_error TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    FOREIGN KEY (batch_id, job_id)
        REFERENCES production_jobs(batch_id, job_id) ON DELETE RESTRICT,
    CHECK (
      (status = 'processing' AND locked_by IS NOT NULL AND lease_expires_at IS NOT NULL)
      OR
      (status <> 'processing' AND locked_by IS NULL AND lease_expires_at IS NULL)
    ),
    CHECK ((status = 'delivered') = (delivered_at IS NOT NULL))
);

CREATE INDEX IF NOT EXISTS ix_production_outbox_ready
    ON production_outbox(available_at, outbox_id)
    WHERE status IN ('pending','failed');

CREATE INDEX IF NOT EXISTS ix_production_outbox_expired
    ON production_outbox(lease_expires_at)
    WHERE status = 'processing';

CREATE TABLE IF NOT EXISTS production_artifacts (
    artifact_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    batch_id TEXT NOT NULL,
    job_id TEXT NOT NULL,
    artifact_type TEXT NOT NULL CHECK (length(btrim(artifact_type)) > 0),
    uri TEXT NOT NULL CHECK (length(btrim(uri)) > 0),
    checksum_sha256 TEXT CHECK (
      checksum_sha256 IS NULL OR checksum_sha256 ~ '^[0-9a-f]{64}$'
    ),
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(metadata) = 'object'),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    FOREIGN KEY (batch_id, job_id)
        REFERENCES production_jobs(batch_id, job_id) ON DELETE RESTRICT,
    UNIQUE (batch_id, job_id, artifact_type, uri)
);

CREATE INDEX IF NOT EXISTS ix_production_artifacts_job
    ON production_artifacts(batch_id, job_id, created_at DESC);

COMMIT;
