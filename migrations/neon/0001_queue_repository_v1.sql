-- QueueRepository v1 — PostgreSQL schema
-- PostgreSQL 15+.
-- Apply only through the approved migration runner after explicit DB provisioning approval.
-- This file defines schema only; it does not connect to or modify a database.
--
-- Migration policy:
--   * The transaction-scoped advisory lock serializes schema migrations.
--   * schema_migrations records the applied version in the same transaction.
--   * checksum_sha256 is populated/verified by the migration runner using the file bytes.
--   * No IF NOT EXISTS is intentional: unexpected pre-existing objects must fail loudly.
--
-- Revision policy: production_batches.revision tracks logical batch-level changes/imports.
-- Per-job heartbeat/lease churn increments production_jobs.version, not batch revision.

BEGIN;

SELECT pg_advisory_xact_lock(741923801, 1);

CREATE TABLE schema_migrations (
    version TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    checksum_sha256 TEXT CHECK (
        checksum_sha256 IS NULL OR checksum_sha256 ~ '^[0-9a-f]{64}$'
    ),
    applied_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE TABLE production_batches (
    batch_id TEXT PRIMARY KEY,
    schema_version SMALLINT NOT NULL DEFAULT 1,
    revision BIGINT NOT NULL DEFAULT 0,
    max_jobs SMALLINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    source_revision BIGINT,
    imported_at TIMESTAMPTZ,
    import_source TEXT,
    CONSTRAINT ck_production_batches_schema_version CHECK (schema_version = 1),
    CONSTRAINT ck_production_batches_revision CHECK (revision >= 0),
    CONSTRAINT ck_production_batches_max_jobs CHECK (max_jobs BETWEEN 1 AND 3),
    CONSTRAINT ck_production_batches_source_revision CHECK (source_revision IS NULL OR source_revision >= 0),
    CONSTRAINT ck_production_batches_import_pair CHECK ((imported_at IS NULL) = (import_source IS NULL))
);

CREATE TABLE production_jobs (
    batch_id TEXT NOT NULL,
    job_id TEXT NOT NULL,
    ordinal SMALLINT NOT NULL,
    topic TEXT NOT NULL,
    pillar TEXT NOT NULL DEFAULT '',
    age TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'queued',
    attempts INTEGER NOT NULL DEFAULT 0,
    max_retries INTEGER NOT NULL DEFAULT 2,
    started_at TIMESTAMPTZ,
    attempt_started_at TIMESTAMPTZ,
    finished_at TIMESTAMPTZ,
    last_error TEXT,
    result JSONB,
    worker_id TEXT,
    fencing_token BIGINT NOT NULL DEFAULT 0,
    heartbeat_at TIMESTAMPTZ,
    lease_expires_at TIMESTAMPTZ,
    version BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    CONSTRAINT pk_production_jobs PRIMARY KEY (batch_id, job_id),
    CONSTRAINT uq_production_jobs_batch_ordinal UNIQUE (batch_id, ordinal),
    CONSTRAINT fk_production_jobs_batch FOREIGN KEY (batch_id)
        REFERENCES production_batches(batch_id) ON DELETE RESTRICT,
    CONSTRAINT ck_production_jobs_ordinal CHECK (ordinal BETWEEN 0 AND 2),
    CONSTRAINT ck_production_jobs_topic CHECK (length(btrim(topic)) > 0),
    CONSTRAINT ck_production_jobs_age CHECK (length(btrim(age)) > 0),
    CONSTRAINT ck_production_jobs_status CHECK (
        status IN ('queued','processing','retry_pending','qc_passed',
                   'waiting_ceo','approved','rejected','failed')
    ),
    CONSTRAINT ck_production_jobs_attempts CHECK (
        attempts >= 0 AND max_retries >= 0 AND attempts <= max_retries + 1
    ),
    CONSTRAINT ck_production_jobs_last_error CHECK (
        last_error IS NULL OR length(last_error) <= 1000
    ),
    CONSTRAINT ck_production_jobs_result CHECK (
        result IS NULL OR jsonb_typeof(result) = 'object'
    ),
    CONSTRAINT ck_production_jobs_fencing CHECK (fencing_token >= 0),
    CONSTRAINT ck_production_jobs_version CHECK (version >= 0),
    CONSTRAINT ck_production_jobs_worker_lease CHECK (
        (status = 'processing'
         AND worker_id IS NOT NULL AND length(btrim(worker_id)) > 0
         AND lease_expires_at IS NOT NULL
         AND heartbeat_at IS NOT NULL
         AND attempt_started_at IS NOT NULL)
        OR
        (status <> 'processing'
         AND worker_id IS NULL AND lease_expires_at IS NULL)
    ),
    CONSTRAINT ck_production_jobs_state_fields CHECK (
        (status = 'queued'
         AND attempts = 0 AND result IS NULL AND finished_at IS NULL)
        OR
        (status = 'processing'
         AND attempts BETWEEN 1 AND max_retries + 1
         AND result IS NULL AND finished_at IS NULL)
        OR
        (status = 'retry_pending'
         AND attempts BETWEEN 1 AND max_retries
         AND result IS NULL AND finished_at IS NULL)
        OR
        (status IN ('qc_passed','waiting_ceo','approved','rejected')
         AND attempts BETWEEN 1 AND max_retries + 1
         AND result IS NOT NULL AND finished_at IS NOT NULL)
        OR
        (status = 'failed'
         AND attempts = max_retries + 1
         AND result IS NULL AND finished_at IS NOT NULL)
    )
);

-- Immutable identifiers prevent UPDATE from moving a job/batch outside the
-- OLD-row deferred checks and leaving the previous batch inconsistent.
CREATE FUNCTION reject_queue_identity_change() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.batch_id IS DISTINCT FROM OLD.batch_id THEN
        RAISE EXCEPTION '% batch_id is immutable', TG_TABLE_NAME
            USING ERRCODE = '55000', CONSTRAINT = 'ck_queue_identity_immutable';
    END IF;
    IF TG_TABLE_NAME = 'production_jobs' THEN
        IF NEW.job_id IS DISTINCT FROM OLD.job_id THEN
            RAISE EXCEPTION 'production_jobs job_id is immutable'
                USING ERRCODE = '55000', CONSTRAINT = 'ck_queue_identity_immutable';
        END IF;
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_production_batches_identity_immutable
BEFORE UPDATE OF batch_id ON production_batches
FOR EACH ROW EXECUTE FUNCTION reject_queue_identity_change();

CREATE TRIGGER trg_production_jobs_identity_immutable
BEFORE UPDATE OF batch_id, job_id ON production_jobs
FOR EACH ROW EXECUTE FUNCTION reject_queue_identity_change();

-- Serialize writers for a batch and reject ordinals outside that batch's configured capacity.
CREATE FUNCTION guard_production_job_capacity() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    configured_max SMALLINT;
BEGIN
    SELECT max_jobs INTO configured_max
      FROM production_batches
     WHERE batch_id = NEW.batch_id
     FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'production batch % does not exist', NEW.batch_id
            USING ERRCODE = '23503', CONSTRAINT = 'fk_production_jobs_batch';
    END IF;
    IF NEW.ordinal < 0 OR NEW.ordinal >= configured_max THEN
        RAISE EXCEPTION 'job ordinal % exceeds batch capacity %', NEW.ordinal, configured_max
            USING ERRCODE = '23514', CONSTRAINT = 'ck_production_jobs_batch_capacity';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_production_jobs_capacity_guard
BEFORE INSERT OR UPDATE OF batch_id, ordinal ON production_jobs
FOR EACH ROW EXECUTE FUNCTION guard_production_job_capacity();

-- Deferred check covers final transaction state, including multi-row inserts and max_jobs reductions.
CREATE FUNCTION check_production_batch_capacity() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    target_batch_id TEXT;
    configured_max SMALLINT;
    actual_count INTEGER;
    has_invalid_ordinal BOOLEAN;
BEGIN
    IF TG_TABLE_NAME = 'production_batches' THEN
        target_batch_id := COALESCE(NEW.batch_id, OLD.batch_id);
    ELSIF TG_OP = 'DELETE' THEN
        target_batch_id := OLD.batch_id;
    ELSE
        target_batch_id := NEW.batch_id;
    END IF;

    SELECT max_jobs INTO configured_max
      FROM production_batches WHERE batch_id = target_batch_id;
    IF NOT FOUND THEN
        RETURN NULL;
    END IF;

    SELECT count(*), COALESCE(bool_or(ordinal >= configured_max), FALSE)
      INTO actual_count, has_invalid_ordinal
      FROM production_jobs WHERE batch_id = target_batch_id;

    IF actual_count < 1 OR actual_count > configured_max OR has_invalid_ordinal THEN
        RAISE EXCEPTION 'batch % contains % jobs; configured capacity is % and at least one job is required',
            target_batch_id, actual_count, configured_max
            USING ERRCODE = '23514', CONSTRAINT = 'ck_production_jobs_batch_capacity';
    END IF;
    RETURN NULL;
END;
$$;

CREATE CONSTRAINT TRIGGER ctr_production_jobs_batch_capacity
AFTER INSERT OR UPDATE OR DELETE ON production_jobs
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION check_production_batch_capacity();

CREATE CONSTRAINT TRIGGER ctr_production_batches_batch_capacity
AFTER INSERT OR UPDATE ON production_batches
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION check_production_batch_capacity();

CREATE UNIQUE INDEX uq_production_jobs_one_processing_per_batch
    ON production_jobs(batch_id) WHERE status = 'processing';

CREATE INDEX ix_production_jobs_claim
    ON production_jobs(batch_id, ordinal)
    WHERE status IN ('queued','retry_pending');

CREATE INDEX ix_production_jobs_status_updated
    ON production_jobs(status, updated_at DESC);

CREATE INDEX ix_production_jobs_expired_lease
    ON production_jobs(lease_expires_at)
    WHERE status = 'processing';

CREATE TABLE production_attempts (
    attempt_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    batch_id TEXT NOT NULL,
    job_id TEXT NOT NULL,
    attempt_no INTEGER NOT NULL,
    worker_id TEXT NOT NULL,
    fencing_token BIGINT NOT NULL,
    started_at TIMESTAMPTZ NOT NULL,
    finished_at TIMESTAMPTZ,
    outcome TEXT,
    error TEXT,
    CONSTRAINT uq_production_attempts_number UNIQUE (batch_id, job_id, attempt_no),
    CONSTRAINT fk_production_attempts_job FOREIGN KEY (batch_id, job_id)
        REFERENCES production_jobs(batch_id, job_id) ON DELETE RESTRICT,
    CONSTRAINT ck_production_attempts_number CHECK (attempt_no >= 1),
    CONSTRAINT ck_production_attempts_worker CHECK (length(btrim(worker_id)) > 0),
    CONSTRAINT ck_production_attempts_fencing CHECK (fencing_token > 0),
    CONSTRAINT ck_production_attempts_outcome CHECK (
        outcome IS NULL OR outcome IN ('succeeded','retry_pending','failed','lease_expired')
    ),
    CONSTRAINT ck_production_attempts_error CHECK (error IS NULL OR length(error) <= 1000),
    CONSTRAINT ck_production_attempts_time CHECK (finished_at IS NULL OR finished_at >= started_at),
    CONSTRAINT ck_production_attempts_closed_pair CHECK (
        (finished_at IS NULL) = (outcome IS NULL)
    )
);

-- A job may have historical attempts, but at most one attempt may remain open.
CREATE UNIQUE INDEX uq_production_attempts_one_open_per_job
    ON production_attempts(batch_id, job_id) WHERE finished_at IS NULL;

CREATE INDEX ix_production_attempts_job
    ON production_attempts(batch_id, job_id, attempt_no DESC);

CREATE FUNCTION validate_production_attempt_insert() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    job_row production_jobs%ROWTYPE;
BEGIN
    SELECT * INTO job_row
      FROM production_jobs
     WHERE batch_id = NEW.batch_id AND job_id = NEW.job_id
     FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'job for attempt does not exist'
            USING ERRCODE = '23503', CONSTRAINT = 'fk_production_attempts_job';
    END IF;
    IF NEW.attempt_no > job_row.attempts THEN
        RAISE EXCEPTION 'attempt number exceeds job attempt counter'
            USING ERRCODE = '23514', CONSTRAINT = 'ck_production_attempts_job_counter';
    END IF;
    IF NEW.finished_at IS NOT NULL OR NEW.outcome IS NOT NULL THEN
        RAISE EXCEPTION 'attempts must be inserted open and closed only by a later state transition'
            USING ERRCODE = '23514', CONSTRAINT = 'ck_production_attempts_insert_open';
    END IF;
    IF job_row.status <> 'processing'
       OR NEW.attempt_no <> job_row.attempts
       OR NEW.worker_id <> job_row.worker_id
       OR NEW.fencing_token <> job_row.fencing_token THEN
        RAISE EXCEPTION 'open attempt must match the active job worker and fencing token'
            USING ERRCODE = '23514', CONSTRAINT = 'ck_production_attempts_active_job';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_production_attempts_validate_insert
BEFORE INSERT ON production_attempts
FOR EACH ROW EXECUTE FUNCTION validate_production_attempt_insert();

-- Attempts are append-only except for the single legal transition open -> closed.
-- Identity and worker/fencing fields can never be rewritten after claim.
CREATE FUNCTION guard_production_attempt_update() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.finished_at IS NOT NULL OR NEW.finished_at IS NULL OR NEW.outcome IS NULL THEN
        RAISE EXCEPTION 'attempt history is immutable; only an open attempt may be closed once'
            USING ERRCODE = '55000', CONSTRAINT = 'ck_production_attempts_close_once';
    END IF;
    IF (NEW.attempt_id, NEW.batch_id, NEW.job_id, NEW.attempt_no,
        NEW.worker_id, NEW.fencing_token, NEW.started_at)
       IS DISTINCT FROM
       (OLD.attempt_id, OLD.batch_id, OLD.job_id, OLD.attempt_no,
        OLD.worker_id, OLD.fencing_token, OLD.started_at) THEN
        RAISE EXCEPTION 'attempt identity and fencing fields are immutable'
            USING ERRCODE = '55000', CONSTRAINT = 'ck_production_attempts_identity_immutable';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_production_attempts_close_once
BEFORE UPDATE ON production_attempts
FOR EACH ROW EXECUTE FUNCTION guard_production_attempt_update();

CREATE FUNCTION reject_production_attempt_delete() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'attempt history cannot be deleted'
        USING ERRCODE = '55000', CONSTRAINT = 'ck_production_attempts_no_delete';
END;
$$;

CREATE TRIGGER trg_production_attempts_no_delete
BEFORE DELETE ON production_attempts
FOR EACH ROW EXECUTE FUNCTION reject_production_attempt_delete();

-- Deferred cross-table invariant:
--   processing job <=> exactly one open attempt matching attempt_no/worker/token.
--   every non-processing job must have zero open attempts.
-- Deferred evaluation permits claim/complete/fail/recovery to update both tables
-- in either statement order within one transaction.
CREATE FUNCTION check_production_job_attempt_consistency() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    target_batch_id TEXT;
    target_job_id TEXT;
    job_row production_jobs%ROWTYPE;
    open_count INTEGER;
    matching_count INTEGER;
    closed_attempt_outcome TEXT;
BEGIN
    IF TG_TABLE_NAME = 'production_jobs' THEN
        IF TG_OP = 'DELETE' THEN
            target_batch_id := OLD.batch_id;
            target_job_id := OLD.job_id;
        ELSE
            target_batch_id := NEW.batch_id;
            target_job_id := NEW.job_id;
        END IF;
    ELSE
        IF TG_OP = 'DELETE' THEN
            target_batch_id := OLD.batch_id;
            target_job_id := OLD.job_id;
        ELSE
            target_batch_id := NEW.batch_id;
            target_job_id := NEW.job_id;
        END IF;
    END IF;

    SELECT * INTO job_row
      FROM production_jobs
     WHERE batch_id = target_batch_id AND job_id = target_job_id;

    IF NOT FOUND THEN
        RETURN NULL;
    END IF;

    SELECT count(*),
           count(*) FILTER (
               WHERE attempt_no = job_row.attempts
                 AND worker_id = job_row.worker_id
                 AND fencing_token = job_row.fencing_token
           )
      INTO open_count, matching_count
      FROM production_attempts
     WHERE batch_id = target_batch_id
       AND job_id = target_job_id
       AND finished_at IS NULL;

    IF job_row.status = 'processing' THEN
        IF open_count <> 1 OR matching_count <> 1 THEN
            RAISE EXCEPTION 'processing job %/% must have exactly one matching open attempt',
                target_batch_id, target_job_id
                USING ERRCODE = '23514', CONSTRAINT = 'ck_production_job_active_attempt';
        END IF;
    ELSIF open_count <> 0 THEN
        RAISE EXCEPTION 'non-processing job %/% cannot have an open attempt',
            target_batch_id, target_job_id
            USING ERRCODE = '23514', CONSTRAINT = 'ck_production_job_no_open_attempt';
    ELSIF job_row.attempts > 0 THEN
        -- A closed attempt must agree with the final job state. This catches
        -- e.g. retry_pending + succeeded and qc_passed + retry_pending.
        SELECT outcome INTO closed_attempt_outcome
          FROM production_attempts
         WHERE batch_id = target_batch_id
           AND job_id = target_job_id
           AND attempt_no = job_row.attempts
           AND fencing_token = job_row.fencing_token
           AND finished_at IS NOT NULL
         ORDER BY attempt_id DESC
         LIMIT 1;

        IF NOT FOUND
           OR (job_row.status IN ('qc_passed','waiting_ceo','approved','rejected')
               AND closed_attempt_outcome <> 'succeeded')
           OR (job_row.status = 'retry_pending'
               AND closed_attempt_outcome NOT IN ('retry_pending','lease_expired'))
           OR (job_row.status = 'failed'
               AND closed_attempt_outcome NOT IN ('failed','lease_expired')) THEN
            RAISE EXCEPTION 'closed attempt outcome does not match job state for %/%',
                target_batch_id, target_job_id
                USING ERRCODE = '23514', CONSTRAINT = 'ck_production_job_attempt_outcome';
        END IF;
    END IF;

    RETURN NULL;
END;
$$;

CREATE CONSTRAINT TRIGGER ctr_production_jobs_attempt_consistency
AFTER INSERT OR UPDATE OR DELETE ON production_jobs
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION check_production_job_attempt_consistency();

CREATE CONSTRAINT TRIGGER ctr_production_attempts_job_consistency
AFTER INSERT OR UPDATE OR DELETE ON production_attempts
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION check_production_job_attempt_consistency();

CREATE TABLE production_audit_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    batch_id TEXT NOT NULL,
    job_id TEXT NOT NULL,
    event_type TEXT NOT NULL,
    from_status TEXT,
    to_status TEXT,
    actor_type TEXT NOT NULL,
    actor_id TEXT,
    decision_id TEXT,
    reason TEXT,
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    CONSTRAINT fk_production_audit_job FOREIGN KEY (batch_id, job_id)
        REFERENCES production_jobs(batch_id, job_id) ON DELETE RESTRICT,
    CONSTRAINT ck_production_audit_event_type CHECK (length(btrim(event_type)) > 0),
    CONSTRAINT ck_production_audit_actor_type CHECK (
        actor_type IN ('system','worker','ceo','migration')
    ),
    CONSTRAINT ck_production_audit_from_status CHECK (
        from_status IS NULL OR from_status IN ('queued','processing','retry_pending','qc_passed',
                                                'waiting_ceo','approved','rejected','failed')
    ),
    CONSTRAINT ck_production_audit_to_status CHECK (
        to_status IS NULL OR to_status IN ('queued','processing','retry_pending','qc_passed',
                                            'waiting_ceo','approved','rejected','failed')
    ),
    CONSTRAINT ck_production_audit_payload CHECK (jsonb_typeof(payload) = 'object')
);

CREATE INDEX ix_production_audit_job_time
    ON production_audit_events(batch_id, job_id, occurred_at DESC);

CREATE TABLE production_ceo_decisions (
    decision_id TEXT PRIMARY KEY,
    batch_id TEXT NOT NULL,
    job_id TEXT NOT NULL,
    actor_id TEXT NOT NULL,
    approved BOOLEAN NOT NULL,
    reason TEXT,
    decided_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    CONSTRAINT uq_production_ceo_decisions_job UNIQUE (batch_id, job_id),
    CONSTRAINT fk_production_ceo_decisions_job FOREIGN KEY (batch_id, job_id)
        REFERENCES production_jobs(batch_id, job_id) ON DELETE RESTRICT,
    CONSTRAINT ck_production_ceo_decisions_actor CHECK (length(btrim(actor_id)) > 0)
);

ALTER TABLE production_audit_events
    ADD CONSTRAINT fk_production_audit_decision
    FOREIGN KEY (decision_id) REFERENCES production_ceo_decisions(decision_id)
    ON DELETE RESTRICT;

CREATE UNIQUE INDEX uq_production_audit_decision_id
    ON production_audit_events(decision_id) WHERE decision_id IS NOT NULL;

-- Audit and CEO decision records are append-only at the schema level.
CREATE FUNCTION reject_immutable_record_mutation() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION '% rows are append-only', TG_TABLE_NAME
        USING ERRCODE = '55000';
END;
$$;

CREATE TRIGGER trg_production_audit_immutable
BEFORE UPDATE OR DELETE ON production_audit_events
FOR EACH ROW EXECUTE FUNCTION reject_immutable_record_mutation();

CREATE TRIGGER trg_production_ceo_decisions_immutable
BEFORE UPDATE OR DELETE ON production_ceo_decisions
FOR EACH ROW EXECUTE FUNCTION reject_immutable_record_mutation();

CREATE TABLE production_outbox (
    outbox_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_key TEXT NOT NULL UNIQUE,
    batch_id TEXT NOT NULL,
    job_id TEXT NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    attempts INTEGER NOT NULL DEFAULT 0,
    available_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    locked_by TEXT,
    fencing_token BIGINT NOT NULL DEFAULT 0,
    lease_expires_at TIMESTAMPTZ,
    delivered_at TIMESTAMPTZ,
    last_error TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    CONSTRAINT fk_production_outbox_job FOREIGN KEY (batch_id, job_id)
        REFERENCES production_jobs(batch_id, job_id) ON DELETE RESTRICT,
    CONSTRAINT ck_production_outbox_event_type CHECK (length(btrim(event_type)) > 0),
    CONSTRAINT ck_production_outbox_payload CHECK (jsonb_typeof(payload) = 'object'),
    CONSTRAINT ck_production_outbox_status CHECK (
        status IN ('pending','processing','delivered','failed')
    ),
    CONSTRAINT ck_production_outbox_attempts CHECK (attempts >= 0),
    CONSTRAINT ck_production_outbox_fencing CHECK (fencing_token >= 0),
    CONSTRAINT ck_production_outbox_worker_lease CHECK (
        (status = 'processing'
         AND locked_by IS NOT NULL AND length(btrim(locked_by)) > 0
         AND fencing_token > 0 AND lease_expires_at IS NOT NULL
         AND delivered_at IS NULL)
        OR
        (status <> 'processing'
         AND locked_by IS NULL AND lease_expires_at IS NULL)
    ),
    CONSTRAINT ck_production_outbox_delivery_time CHECK (
        (status = 'delivered') = (delivered_at IS NOT NULL)
    ),
    CONSTRAINT ck_production_outbox_error CHECK (last_error IS NULL OR length(last_error) <= 1000)
);

CREATE INDEX ix_production_outbox_ready
    ON production_outbox(available_at, outbox_id)
    WHERE status IN ('pending','failed');

CREATE INDEX ix_production_outbox_expired
    ON production_outbox(lease_expires_at)
    WHERE status = 'processing';

CREATE TABLE production_artifacts (
    artifact_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    batch_id TEXT NOT NULL,
    job_id TEXT NOT NULL,
    artifact_type TEXT NOT NULL,
    uri TEXT NOT NULL,
    checksum_sha256 TEXT,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    CONSTRAINT fk_production_artifacts_job FOREIGN KEY (batch_id, job_id)
        REFERENCES production_jobs(batch_id, job_id) ON DELETE RESTRICT,
    CONSTRAINT uq_production_artifacts_identity UNIQUE (batch_id, job_id, artifact_type, uri),
    CONSTRAINT ck_production_artifacts_type CHECK (length(btrim(artifact_type)) > 0),
    CONSTRAINT ck_production_artifacts_uri CHECK (length(btrim(uri)) > 0),
    CONSTRAINT ck_production_artifacts_checksum CHECK (
        checksum_sha256 IS NULL OR checksum_sha256 ~ '^[0-9a-f]{64}$'
    ),
    CONSTRAINT ck_production_artifacts_metadata CHECK (jsonb_typeof(metadata) = 'object')
);

CREATE INDEX ix_production_artifacts_job
    ON production_artifacts(batch_id, job_id, created_at DESC);

INSERT INTO schema_migrations(version, name)
VALUES ('0001', 'queue_repository_v1');

COMMIT;
