from __future__ import annotations

import os
import unittest
from unittest.mock import patch

from pipeline.staging_render_runtime import (
    StagingRenderRuntimeConfigError,
    build_staging_render_worker,
)


BASE_ENV = {
    "KVP_RUNTIME_ENV": "staging",
    "KVP_NEON_TARGET": "staging",
    "KVP_ENABLE_STAGING_RENDER_WORKER": "true",
    "NEON_DATABASE_URL": "postgresql://user:pass@ep-muddy-lab-biju22j8.c-5.ap-southeast-1.aws.neon.tech/neondb",
    "NEON_ARTIFACTS_BUCKET": "kvp-staging-artifacts",
    "AWS_ENDPOINT_URL_S3": "https://br-green-bread-bizztdvg.storage.c-5.ap-southeast-1.aws.neon.tech",
    "AWS_REGION": "ap-southeast-1",
    "NEON_RENDER_WORKER_ID": "test-render-worker",
}


class FakeRepository:
    pass


class FakeArtifactStore:
    def put_file(self, *args, **kwargs):
        raise AssertionError("artifact upload must not run while building runtime")


class TestStagingRenderRuntime(unittest.TestCase):
    def test_builds_injected_worker_only_with_explicit_staging_opt_in(self):
        with patch.dict(os.environ, BASE_ENV, clear=True):
            worker = build_staging_render_worker(
                repository=FakeRepository(),
                artifact_store=FakeArtifactStore(),
            )
        self.assertTrue(callable(worker))

    def test_rejects_missing_opt_in(self):
        env = dict(BASE_ENV)
        env["KVP_ENABLE_STAGING_RENDER_WORKER"] = "false"
        with patch.dict(os.environ, env, clear=True):
            with self.assertRaises(StagingRenderRuntimeConfigError):
                build_staging_render_worker(
                    repository=FakeRepository(),
                    artifact_store=FakeArtifactStore(),
                )

    def test_rejects_production_database_even_if_runtime_says_staging(self):
        env = dict(BASE_ENV)
        env["NEON_DATABASE_URL"] = (
            "postgresql://user:pass@ep-fragrant-sunset-biowf60v.c-5.ap-southeast-1.aws.neon.tech/neondb"
        )
        with patch.dict(os.environ, env, clear=True):
            with self.assertRaises(StagingRenderRuntimeConfigError):
                build_staging_render_worker(
                    repository=FakeRepository(),
                    artifact_store=FakeArtifactStore(),
                )

    def test_rejects_wrong_bucket(self):
        env = dict(BASE_ENV)
        env["NEON_ARTIFACTS_BUCKET"] = "uploads"
        with patch.dict(os.environ, env, clear=True):
            with self.assertRaises(StagingRenderRuntimeConfigError):
                build_staging_render_worker(
                    repository=FakeRepository(),
                    artifact_store=FakeArtifactStore(),
                )

    def test_rejects_non_staging_object_storage_endpoint(self):
        env = dict(BASE_ENV)
        env["AWS_ENDPOINT_URL_S3"] = "https://production.storage.example"
        with patch.dict(os.environ, env, clear=True):
            with self.assertRaisesRegex(StagingRenderRuntimeConfigError, "Endpoint Object Storage"):
                build_staging_render_worker(repository=FakeRepository(), artifact_store=FakeArtifactStore())

    def test_rejects_wrong_object_storage_region(self):
        env = dict(BASE_ENV)
        env["AWS_REGION"] = "us-east-1"
        with patch.dict(os.environ, env, clear=True):
            with self.assertRaisesRegex(StagingRenderRuntimeConfigError, "Region Object Storage"):
                build_staging_render_worker(repository=FakeRepository(), artifact_store=FakeArtifactStore())

    def test_rejects_non_staging_target(self):
        env = dict(BASE_ENV)
        env["KVP_NEON_TARGET"] = "production"
        with patch.dict(os.environ, env, clear=True):
            with self.assertRaises(StagingRenderRuntimeConfigError):
                build_staging_render_worker(
                    repository=FakeRepository(),
                    artifact_store=FakeArtifactStore(),
                )


if __name__ == "__main__":
    unittest.main()
