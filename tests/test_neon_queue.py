"""Offline tests for Neon QueueRepository configuration and validation."""
import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from pipeline.neon_queue import QueueRepository, _json_object, _positive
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
