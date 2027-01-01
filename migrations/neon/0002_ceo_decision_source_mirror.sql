-- CEO decision source mirror v1 — additive schema only.
-- Draft for review. Do NOT apply to Neon without separate explicit approval.
-- GitHub manifest HMAC remains the authority; these columns are an immutable mirror.

BEGIN;

SELECT pg_advisory_xact_lock(741923801, 2);

ALTER TABLE production_ceo_decisions
    ADD COLUMN source_system TEXT,
    ADD COLUMN source_decision_id TEXT,
    ADD COLUMN idempotency_key TEXT,
    ADD COLUMN source_event_sha256 TEXT,
    ADD COLUMN source_signature_sha256 TEXT,
    ADD COLUMN content_id TEXT,
    ADD COLUMN authenticated_actor TEXT,
    ADD COLUMN source_actor TEXT,
    ADD COLUMN source_decided_at TIMESTAMPTZ,
    ADD COLUMN video_file_id TEXT,
    ADD COLUMN manifest_file_id TEXT,
    ADD COLUMN package_sha256 TEXT,
    ADD COLUMN method TEXT;

ALTER TABLE production_ceo_decisions
    ADD CONSTRAINT ck_production_ceo_source_mirror_complete CHECK (
        (
            source_system IS NULL
            AND source_decision_id IS NULL
            AND idempotency_key IS NULL
            AND source_event_sha256 IS NULL
            AND source_signature_sha256 IS NULL
            AND content_id IS NULL
            AND authenticated_actor IS NULL
            AND source_actor IS NULL
            AND source_decided_at IS NULL
            AND video_file_id IS NULL
            AND manifest_file_id IS NULL
            AND package_sha256 IS NULL
            AND method IS NULL
        ) OR (
            source_system = 'github_manifest_hmac'
            AND source_decision_id = decision_id
            AND source_decision_id ~ '^[0-9a-f]{64}$'
            AND idempotency_key = 'ceo-manifest-v1:' || source_event_sha256
            AND source_event_sha256 ~ '^[0-9a-f]{64}$'
            AND source_signature_sha256 ~ '^[0-9a-f]{64}$'
            AND content_id IS NOT NULL AND length(btrim(content_id)) > 0
            AND authenticated_actor IS NOT NULL
            AND lower(authenticated_actor) = lower(actor_id)
            AND source_actor IS NOT NULL
            AND lower(source_actor) = lower(authenticated_actor)
            AND source_decided_at IS NOT NULL
            AND video_file_id IS NOT NULL AND length(btrim(video_file_id)) > 0
            AND manifest_file_id IS NOT NULL AND length(btrim(manifest_file_id)) > 0
            AND package_sha256 ~ '^[0-9a-f]{64}$'
            AND method = 'dashboard'
            AND approved = TRUE
        )
    );

CREATE UNIQUE INDEX uq_production_ceo_source_decision
    ON production_ceo_decisions(source_system, source_decision_id)
    WHERE source_decision_id IS NOT NULL;

CREATE UNIQUE INDEX uq_production_ceo_idempotency_key
    ON production_ceo_decisions(idempotency_key)
    WHERE idempotency_key IS NOT NULL;

CREATE INDEX ix_production_ceo_content_id
    ON production_ceo_decisions(content_id)
    WHERE content_id IS NOT NULL;

INSERT INTO schema_migrations(version, name)
VALUES ('0002', 'ceo_decision_source_mirror_v1');

COMMIT;
