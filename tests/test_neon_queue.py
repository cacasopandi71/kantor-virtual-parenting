"""Offline tests for Neon QueueRepository configuration and validation."""
import os
import unittest
from pathlib import Path
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from pipeline.neon_queue import (
    QueueRepository, _close_exactly_one_attempt, _completion_attempt_matches,
    _job, _json_object, _map_database_error, _positive, _timestamp,
)
from pipeline.queue import QueueError


class GitHubCEOManifestEntrypointTests(unittest.TestCase):
    def test_public_entrypoint_loads_manifest_from_fixed_github_loader(self):
        repository = QueueRepository.__new__(QueueRepository)
        marker = {"status": "waiting_ceo"}
        manifest = {"id": "job-123", "status": "approved", "stage": "publisher"}
        with patch(
            "pipeline.github_manifest.load_authoritative_ceo_manifest",
            return_value={"manifest": manifest, "blob_sha": "a" * 40,
                          "repository": "cacasopandi71/kantor-virtual-parenting",
                          "branch": "main", "path": "state/manifests/job-123.json"},
        ) as loader, patch.object(repository, "_mirror_verified_manifest",
                                  return_value=marker) as mirror:
            result = repository.mirror_ceo_decision_from_github(
                "batch-123", "job-123", signing_secret="x" * 32,
                expected_ceo_email="caca.sopandi@gmail.com", github_token="test-token",
            )
        self.assertIs(result, marker)
        loader.assert_called_once_with("job-123", token="test-token")
        mirror.assert_called_once_with(
            "batch-123", "job-123", manifest,
            signing_secret="x" * 32,
            expected_ceo_email="caca.sopandi@gmail.com",
        )

    def test_public_entrypoint_rejects_missing_source_manifest(self):
        repository = QueueRepository.__new__(QueueRepository)
        with patch("pipeline.github_manifest.load_authoritative_ceo_manifest",
                   side_effect=LookupError("GITHUB_MANIFEST_NOT_FOUND")):
            with self.assertRaises(QueueError) as raised:
                repository.mirror_ceo_decision_from_github("batch-123", "job-123")
        self.assertEqual(raised.exception.code, "SOURCE_MANIFEST_NOT_FOUND")


class NeonQueueConfigurationTests(unittest.TestCase):
    def test_missing_dsn_fails_without_connecting(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(QueueError) as raised:
                QueueRepository()
        self.assertEqual(raised.exception.code, "CONFIG_MISSING")

    def test_injected_connection_factory_is_supported(self):
        marker = object()
        repository = QueueRepository(connection_factory=lambda: marker)
        self.assertIs(repository._factory(), marker)

    def test_explicit_dsn_does_not_connect_during_construction(self):
        repository = QueueRepository(
            dsn="postgresql://placeholder.invalid/db",
            connection_factory=lambda: None,
        )
        self.assertEqual(repository._dsn, "postgresql://placeholder.invalid/db")

    def test_positive_integer_validation_rejects_bool_and_zero(self):
        for value in (True, 0, -1, 1.5):
            with self.subTest(value=value), self.assertRaises(QueueError) as raised:
                _positive(value, "lease_seconds")
            self.assertEqual(raised.exception.code, "INVALID_ARGUMENT")

    def test_json_payload_must_be_finite_object(self):
        self.assertEqual(_json_object({"ok": True}, "result"), '{"ok": true}')
        for value in ([], "text", {"bad": float("nan")}):
            with self.subTest(value=value), self.assertRaises(QueueError) as raised:
                _json_object(value, "result")
            self.assertEqual(raised.exception.code, "INVALID_ARGUMENT")


    def test_attempt_close_requires_exactly_one_returned_row(self):
        class Cursor:
            def __init__(self, rows):
                self.rows = rows
                self.executed = None

            def execute(self, sql, params):
                self.executed = (sql, params)

            def fetchall(self):
                return self.rows

        cursor = Cursor([(17,)])
        _close_exactly_one_attempt(cursor, "UPDATE ... RETURNING attempt_id", ("b", "j"), "complete")
        self.assertEqual(cursor.executed[1], ("b", "j"))

        for rows in ([], [(17,), (18,)]):
            with self.subTest(rows=rows), self.assertRaises(QueueError) as raised:
                _close_exactly_one_attempt(Cursor(rows), "UPDATE ... RETURNING attempt_id", (), "fail")
            self.assertEqual(raised.exception.code, "ATTEMPT_INTEGRITY")

    def test_attempt_close_integrity_error_rolls_back_enclosing_transaction(self):
        class Cursor:
            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                return False

            def execute(self, sql, params):
                pass

            def fetchall(self):
                return []

        class Connection:
            def __init__(self):
                self.rolled_back = False
                self.committed = False

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                self.rolled_back = exc_type is not None
                self.committed = exc_type is None
                return False

            def cursor(self):
                return Cursor()

            def close(self):
                pass

        connection = Connection()
        repository = QueueRepository(connection_factory=lambda: connection)
        with self.assertRaises(QueueError) as raised:
            with repository._connection() as conn, conn.cursor() as cur:
                _close_exactly_one_attempt(
                    cur, "UPDATE ... RETURNING attempt_id", (), "recover_stale"
                )
        self.assertEqual(raised.exception.code, "ATTEMPT_INTEGRITY")
        self.assertTrue(connection.rolled_back)
        self.assertFalse(connection.committed)

    def test_fencing_rejects_stale_worker_and_expired_lease(self):
        now = datetime.now(timezone.utc)
        base = {
            "status": "processing", "worker_id": "worker-a", "fencing_token": 7,
            "lease_expires_at": now + timedelta(minutes=1), "db_now": now,
        }
        QueueRepository._fence(base, "worker-a", 7)
        with self.assertRaises(QueueError) as raised:
            QueueRepository._fence(base, "worker-b", 7)
        self.assertEqual(raised.exception.code, "STALE_WORKER")
        expired = {**base, "lease_expires_at": now - timedelta(seconds=1)}
        with self.assertRaises(QueueError) as raised:
            QueueRepository._fence(expired, "worker-a", 7)
        self.assertEqual(raised.exception.code, "LEASE_EXPIRED")


    def test_ddl_function_bodies_use_valid_dollar_quote_delimiters(self):
        ddl_path = Path(__file__).resolve().parents[1] / "migrations" / "neon" / "0001_queue_repository_v1.sql"
        ddl = ddl_path.read_text(encoding="utf-8")
        self.assertEqual(ddl.count("LANGUAGE plpgsql AS $"), 8)
        self.assertNotIn("LANGUAGE plpgsql AS $\n", ddl)
        self.assertNotIn("\n$;\n", ddl)

    def test_complete_idempotency_accepts_only_current_successful_attempt(self):
        job = {"status": "approved", "attempts": 2, "fencing_token": 9}
        current = {
            "outcome": "succeeded", "attempt_no": 2,
            "fencing_token": 9, "worker_id": "worker-b",
        }
        self.assertTrue(_completion_attempt_matches(job, current, "worker-b", 9))
        stale_retry = {**current, "outcome": "retry_pending", "attempt_no": 1,
                       "fencing_token": 8, "worker_id": "worker-a"}
        self.assertFalse(_completion_attempt_matches(job, stale_retry, "worker-a", 8))
        stale_success = {**current, "attempt_no": 1, "fencing_token": 8,
                         "worker_id": "worker-a"}
        self.assertFalse(_completion_attempt_matches(job, stale_success, "worker-a", 8))
        self.assertFalse(_completion_attempt_matches(job, None, "worker-b", 9))

    def test_postgres_sqlstate_maps_to_stable_repository_codes(self):
        class Diagnostic:
            def __init__(self, constraint_name=None):
                self.constraint_name = constraint_name

        class PgError(Exception):
            def __init__(self, sqlstate, constraint_name=None):
                self.sqlstate = sqlstate
                self.diag = Diagnostic(constraint_name)

        cases = (
            ("23505", None, "DUPLICATE_ID"),
            ("23505", "production_ceo_decisions_pkey", "IDEMPOTENCY_CONFLICT"),
            ("23505", "uq_production_attempts_one_open_per_job", "ATTEMPT_INTEGRITY"),
            ("23503", "fk_production_jobs_batch", "REFERENCE_NOT_FOUND"),
            ("23514", "ck_production_job_active_attempt", "ATTEMPT_INTEGRITY"),
            ("23514", "ck_production_job_attempt_outcome", "ATTEMPT_INTEGRITY"),
            ("55000", "ck_queue_identity_immutable", "IMMUTABLE_RECORD"),
            ("55000", "ck_production_attempts_close_once", "IMMUTABLE_RECORD"),
            ("23514", "ck_production_jobs_topic", "CONSTRAINT_VIOLATION"),
            ("40P01", None, "TRANSACTION_RETRYABLE"),
            ("40001", None, "TRANSACTION_RETRYABLE"),
            ("55P03", None, "LOCK_UNAVAILABLE"),
            ("08006", None, "DATABASE_ERROR"),
        )
        for sqlstate, constraint, expected in cases:
            with self.subTest(sqlstate=sqlstate, constraint=constraint):
                self.assertEqual(
                    _map_database_error(PgError(sqlstate, constraint)).code,
                    expected,
                )


    def test_ddl_enforces_closed_attempt_outcome_and_immutable_identity(self):
        ddl_path = Path(__file__).resolve().parents[1] / "migrations" / "neon" / "0001_queue_repository_v1.sql"
        ddl = ddl_path.read_text(encoding="utf-8")
        self.assertIn("ck_production_job_attempt_outcome", ddl)
        self.assertIn("closed_attempt_outcome <> 'succeeded'", ddl)
        self.assertIn("closed_attempt_outcome NOT IN ('retry_pending','lease_expired')", ddl)
        self.assertIn("closed_attempt_outcome NOT IN ('failed','lease_expired')", ddl)
        self.assertIn("CREATE FUNCTION reject_queue_identity_change()", ddl)
        self.assertIn("trg_production_batches_identity_immutable", ddl)
        self.assertIn("trg_production_jobs_identity_immutable", ddl)
        self.assertIn("NEW.batch_id IS DISTINCT FROM OLD.batch_id", ddl)
        self.assertIn("NEW.job_id IS DISTINCT FROM OLD.job_id", ddl)

    def test_timestamp_serialization_is_consistent_for_job_fields(self):
        instant = datetime(2026, 12, 3, 10, 15, tzinfo=timezone.utc)
        serialized = _job({
            "job_id": "job-1", "status": "qc_passed",
            "started_at": instant, "finished_at": instant,
        })
        self.assertEqual(serialized["started_at"], instant.isoformat())
        self.assertEqual(serialized["finished_at"], instant.isoformat())
        self.assertIsNone(_timestamp(None))
        self.assertEqual(_timestamp(instant), instant.isoformat())

    def test_recover_stale_limits_batch_locks_to_requested_limit(self):
        class Cursor:
            def __init__(self):
                self.executed = None

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                return False

            def execute(self, sql, params=()):
                self.executed = (sql, params)

            def fetchall(self):
                return []

        class Connection:
            def __init__(self):
                self.cur = Cursor()

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                return False

            def cursor(self):
                return self.cur

            def close(self):
                pass

        connection = Connection()
        repository = QueueRepository(connection_factory=lambda: connection)
        self.assertEqual(repository.recover_stale(limit=7), [])
        sql, params = connection.cur.executed
        self.assertIn("LIMIT %s FOR UPDATE OF b SKIP LOCKED", sql)
        self.assertEqual(params, (7,))


if __name__ == "__main__":
    unittest.main()


class CEODecisionFailClosedTests(unittest.TestCase):
    def test_raw_ceo_decision_is_rejected_without_database_connection(self):
        repository = QueueRepository(
            dsn="postgresql://placeholder.invalid/db",
            connection_factory=lambda: (_ for _ in ()).throw(AssertionError("must not connect")),
        )
        with self.assertRaises(QueueError) as raised:
            repository.decide_ceo(
                "batch", "job", approved=True, actor_id="claimed-ceo",
                decision_id="unverified-decision",
            )
        self.assertEqual(raised.exception.code, "SOURCE_RECEIPT_REQUIRED")
