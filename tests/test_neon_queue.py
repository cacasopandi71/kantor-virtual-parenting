"""Offline tests for Neon QueueRepository configuration and validation."""
import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from pipeline.neon_queue import (
    QueueRepository, _close_exactly_one_attempt, _json_object, _positive,
)
from pipeline.queue import QueueError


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


if __name__ == "__main__":
    unittest.main()
