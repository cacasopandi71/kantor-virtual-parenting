"""Offline tests for Neon QueueRepository configuration and validation."""
import os
import unittest
from unittest.mock import patch

from pipeline.neon_queue import QueueRepository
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


if __name__ == "__main__":
    unittest.main()
