import hashlib
import os
import unittest
from pathlib import Path
from unittest.mock import patch

from pipeline.staging_outbox_runtime import (
    StagingRuntimeConfigError,
    build_staging_outbox_worker,
    run_staging_once,
)


VIDEO = b"staging runtime integration video"


class FakeRepository:
    def __init__(self, event=None):
        self.claims = []
        self.event = event
        self.completed = []
        self.failed = []

    def claim_outbox_next(self, **kwargs):
        self.claims.append(kwargs)
        return self.event

    def heartbeat_outbox(self, *args, **kwargs):
        return {"fencing_token": kwargs["fencing_token"]}

    def complete_drive_handoff(self, outbox_id, **kwargs):
        self.completed.append((outbox_id, kwargs))
        return {"status": "delivered", "drive_receipt": kwargs["drive_receipt"]}

    def fail_outbox(self, outbox_id, **kwargs):
        self.failed.append((outbox_id, kwargs))


class FakeStore:
    def get_file(self, ref, destination):
        Path(destination).write_bytes(VIDEO)


class FakeDrive:
    def __init__(self):
        self.files = []

    def unggah(self, path, folder, name, description="", guard=None):
        file_id = f"drive-{len(self.files) + 1}"
        content = Path(path).read_bytes()
        self.files.append((name, folder, content))
        return {
            "id": file_id,
            "md5": hashlib.md5(content, usedforsecurity=False).hexdigest(),
            "reused": False,
        }


def drive_event():
    sha = hashlib.sha256(VIDEO).hexdigest()
    md5 = hashlib.md5(VIDEO, usedforsecurity=False).hexdigest()
    return {
        "outbox_id": 17,
        "fencing_token": 1,
        "event_type": "drive_review_handoff",
        "job_id": "job-runtime",
        "created_at": "2026-12-04T08:00:00+07:00",
        "payload": {
            "qc_passed": True,
            "artifact_type": "video",
            "artifact_ref": {
                "uri": f"s3://kvp-staging-artifacts/jobs/batch-runtime/job-runtime/video/{sha}",
                "bucket": "kvp-staging-artifacts",
                "key": f"jobs/batch-runtime/job-runtime/video/{sha}",
                "sha256": sha, "md5": md5, "size": len(VIDEO),
                "content_type": "video/mp4",
            },
            "manifest": {
                "id": "job-runtime", "title": "Uji integrasi", "stage": "arsip",
                "status": "ok", "updated_at": "2026-12-04T08:00:00+07:00",
                "production": {
                    "script_sha256": "a" * 64, "llm_provider": "test",
                    "tts_provider": "test", "music_id": "music",
                    "credits": "licensed",
                    "qa": {"kehangatan": 5, "akurasi": 5, "kesesuaian_usia": 5},
                    "clips": [{"provider": "pexels", "id": "clip",
                               "url": "https://www.pexels.com/video/clip/"}],
                },
            },
        },
    }


def staging_env(**overrides):
    values = {
        "NEON_DATABASE_URL": "postgresql://staging_user:placeholder@ep-muddy-lab-biju22j8.c-5.ap-southeast-1.aws.neon.tech/neondb",
        "KVP_RUNTIME_ENV": "staging",
        "KVP_ENABLE_STAGING_DRIVE_HANDOFF": "true",
        "KVP_NEON_TARGET": "staging",
        "NEON_ARTIFACTS_BUCKET": "kvp-staging-artifacts",
        "AWS_ENDPOINT_URL_S3": "https://br-green-bread-bizztdvg.storage.c-5.ap-southeast-1.aws.neon.tech",
        "AWS_REGION": "ap-southeast-1",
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


    def test_rejects_production_neon_endpoint_even_when_target_says_staging(self):
        repo, store, drive = FakeRepository(), FakeStore(), FakeDrive()
        env = staging_env(
            NEON_DATABASE_URL="postgresql://user:placeholder@ep-fragrant-sunset-biowf60v.c-5.ap-southeast-1.aws.neon.tech/neondb",
        )
        with patch.dict(os.environ, env, clear=True):
            with self.assertRaisesRegex(StagingRuntimeConfigError, "endpoint writable Neon staging"):
                build_staging_outbox_worker(repository=repo, artifact_store=store, drive=drive)
        self.assertEqual(repo.claims, [])
        self.assertEqual(drive.files, [])

    def test_rejects_missing_neon_database_url(self):
        env = staging_env()
        env.pop("NEON_DATABASE_URL")
        with patch.dict(os.environ, env, clear=True):
            with self.assertRaisesRegex(StagingRuntimeConfigError, "NEON_DATABASE_URL"):
                build_staging_outbox_worker(
                    repository=FakeRepository(), artifact_store=FakeStore(), drive=FakeDrive(),
                )

    def test_rejects_non_staging_bucket(self):
        with patch.dict(os.environ, staging_env(NEON_ARTIFACTS_BUCKET="production-bucket"), clear=True):
            with self.assertRaisesRegex(StagingRuntimeConfigError, "Bucket harus"):
                build_staging_outbox_worker(
                    repository=FakeRepository(), artifact_store=FakeStore(), drive=FakeDrive(),
                )

    def test_rejects_non_staging_object_storage_endpoint(self):
        env = staging_env(AWS_ENDPOINT_URL_S3="https://production.storage.example")
        with patch.dict(os.environ, env, clear=True):
            with self.assertRaisesRegex(StagingRuntimeConfigError, "Endpoint Object Storage"):
                build_staging_outbox_worker(repository=FakeRepository(), artifact_store=FakeStore(), drive=FakeDrive())

    def test_rejects_wrong_object_storage_region(self):
        env = staging_env(AWS_REGION="us-east-1")
        with patch.dict(os.environ, env, clear=True):
            with self.assertRaisesRegex(StagingRuntimeConfigError, "Region Object Storage"):
                build_staging_outbox_worker(repository=FakeRepository(), artifact_store=FakeStore(), drive=FakeDrive())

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

    def test_run_once_composes_processor_and_commits_drive_receipt(self):
        repo, store, drive = FakeRepository(drive_event()), FakeStore(), FakeDrive()
        with patch.dict(os.environ, staging_env(), clear=True):
            result = run_staging_once(
                repository=repo, artifact_store=store, drive=drive,
            )
        self.assertEqual(len(drive.files), 2)
        self.assertEqual([item[0] for item in drive.files],
                         ["job-runtime.mp4", "job-runtime.json"])
        self.assertEqual(len(repo.completed), 1)
        self.assertEqual(repo.completed[0][0], 17)
        self.assertEqual(repo.completed[0][1]["fencing_token"], 1)
        self.assertEqual(result["status"], "delivered")
        self.assertEqual(result["drive_receipt"]["manifest_id"], "job-runtime")
        self.assertEqual(repo.failed, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
