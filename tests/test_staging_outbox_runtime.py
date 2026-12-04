import os
import unittest
from unittest.mock import patch

from pipeline.staging_outbox_runtime import (
    StagingRuntimeConfigError,
    build_staging_outbox_worker,
    run_staging_once,
)


class FakeRepository:
    def __init__(self):
        self.claims = []

    def claim_outbox_next(self, **kwargs):
        self.claims.append(kwargs)
        return None


class FakeStore:
    pass


class FakeDrive:
    pass


def staging_env(**overrides):
    values = {
        "KVP_RUNTIME_ENV": "staging",
        "KVP_ENABLE_STAGING_DRIVE_HANDOFF": "true",
        "KVP_NEON_TARGET": "staging",
        "NEON_ARTIFACTS_BUCKET": "kvp-staging-artifacts",
        "DRIVE_WAITING_FOLDER_ID": "folder-waiting",
        "NEON_OUTBOX_WORKER_ID": "staging-worker-1",
        "NEON_OUTBOX_LEASE_SECONDS": "90",
        "NEON_OUTBOX_HEARTBEAT_SECONDS": "20",
        "NEON_OUTBOX_RETRY_SECONDS": "60",
    }
    values.update(overrides)
    return values


class TestStagingOutboxRuntime(unittest.TestCase):
    def test_builds_injected_dependencies_without_network_calls(self):
        repo, store, drive = FakeRepository(), FakeStore(), FakeDrive()
        with patch.dict(os.environ, staging_env(), clear=True):
            actual_repo, config, processor = build_staging_outbox_worker(
                repository=repo, artifact_store=store, drive=drive,
            )
        self.assertIs(actual_repo, repo)
        self.assertEqual(config.worker_id, "staging-worker-1")
        self.assertTrue(callable(processor))
        self.assertEqual(repo.claims, [])

    def test_requires_staging_environment(self):
        with patch.dict(os.environ, staging_env(KVP_RUNTIME_ENV="production"), clear=True):
            with self.assertRaisesRegex(StagingRuntimeConfigError, "hanya boleh"):
                build_staging_outbox_worker(
                    repository=FakeRepository(), artifact_store=FakeStore(), drive=FakeDrive(),
                )

    def test_requires_explicit_enable_flag(self):
        with patch.dict(os.environ, staging_env(KVP_ENABLE_STAGING_DRIVE_HANDOFF="false"), clear=True):
            with self.assertRaisesRegex(StagingRuntimeConfigError, "belum diizinkan"):
                build_staging_outbox_worker(
                    repository=FakeRepository(), artifact_store=FakeStore(), drive=FakeDrive(),
                )

    def test_requires_explicit_neon_staging_target(self):
        with patch.dict(os.environ, staging_env(KVP_NEON_TARGET="production"), clear=True):
            with self.assertRaisesRegex(StagingRuntimeConfigError, "Database target"):
                build_staging_outbox_worker(
                    repository=FakeRepository(), artifact_store=FakeStore(), drive=FakeDrive(),
                )

    def test_rejects_non_staging_bucket(self):
        with patch.dict(os.environ, staging_env(NEON_ARTIFACTS_BUCKET="production-bucket"), clear=True):
            with self.assertRaisesRegex(StagingRuntimeConfigError, "Bucket harus"):
                build_staging_outbox_worker(
                    repository=FakeRepository(), artifact_store=FakeStore(), drive=FakeDrive(),
                )

    def test_rejects_invalid_lease_configuration(self):
        with patch.dict(os.environ, staging_env(NEON_OUTBOX_HEARTBEAT_SECONDS="30"), clear=True):
            with self.assertRaisesRegex(StagingRuntimeConfigError, "lease/heartbeat"):
                build_staging_outbox_worker(
                    repository=FakeRepository(), artifact_store=FakeStore(), drive=FakeDrive(),
                )

    def test_run_once_claims_only_drive_review_handoff_and_no_event_is_noop(self):
        repo = FakeRepository()
        with patch.dict(os.environ, staging_env(), clear=True):
            result = run_staging_once(
                repository=repo, artifact_store=FakeStore(), drive=FakeDrive(),
            )
        self.assertIsNone(result)
        self.assertEqual(repo.claims, [{
            "worker_id": "staging-worker-1",
            "lease_seconds": 90,
            "event_types": ["drive_review_handoff"],
        }])


if __name__ == "__main__":
    unittest.main(verbosity=2)
