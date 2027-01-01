from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from pipeline.staging_queue_cli import main
from pipeline.staging_queue_runtime import (
    StagingQueueRuntimeError,
    build_staging_queue_repository,
)


class FakeRepository:
    def __init__(self):
        self.calls = []

    def create_batch(self, jobs, *, batch_id=None, max_jobs=3):
        self.calls.append((jobs, batch_id, max_jobs))
        return {
            "batch_id": batch_id or "generated-batch",
            "jobs": [{"job_id": item.get("job_id", "generated-job"), "status": "queued"} for item in jobs],
        }


class TestStagingQueueIntake(unittest.TestCase):
    def test_runtime_requires_staging_and_explicit_write_opt_in(self):
        base = {
            "KVP_RUNTIME_ENV": "staging",
            "KVP_NEON_TARGET": "staging",
            "KVP_ENABLE_STAGING_QUEUE_WRITE": "true",
            "NEON_DATABASE_URL": "postgresql://user:pass@ep-muddy-lab-biju22j8.c-5.ap-southeast-1.aws.neon.tech/neondb",
        }
        with patch.dict(os.environ, base, clear=True):
            self.assertIs(build_staging_queue_repository(repository=object()).__class__, object)
            with patch.dict(os.environ, {"KVP_ENABLE_STAGING_QUEUE_WRITE": "false"}):
                with self.assertRaises(StagingQueueRuntimeError):
                    build_staging_queue_repository(repository=object())

    def test_runtime_rejects_production_database_host(self):
        env = {
            "KVP_RUNTIME_ENV": "staging",
            "KVP_NEON_TARGET": "staging",
            "KVP_ENABLE_STAGING_QUEUE_WRITE": "true",
            "NEON_DATABASE_URL": "postgresql://user:pass@ep-fragrant-sunset-biowf60v.c-5.ap-southeast-1.aws.neon.tech/neondb",
        }
        with patch.dict(os.environ, env, clear=True):
            with self.assertRaises(StagingQueueRuntimeError):
                build_staging_queue_repository(repository=object())

    def test_cli_creates_requested_batch_with_explicit_jobs(self):
        repository = FakeRepository()
        output = io.StringIO()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "batch.json"
            jobs = [{"job_id": "job-1", "topic": "Bermain bersama", "pillar": "permainan_5_menit"}]
            path.write_text(json.dumps({"batch_id": "batch-1", "max_jobs": 2, "jobs": jobs}), encoding="utf-8")
            with redirect_stdout(output):
                code = main(["--file", str(path)], repository_factory=lambda: repository)
        self.assertEqual(code, 0)
        self.assertEqual(repository.calls, [(jobs, "batch-1", 2)])
        self.assertEqual(json.loads(output.getvalue())["batch_id"], "batch-1")

    def test_cli_rejects_invalid_json_shape_without_repository_write(self):
        repository = FakeRepository()
        errors = io.StringIO()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "batch.json"
            path.write_text('{"jobs":"not-a-list"}', encoding="utf-8")
            with redirect_stderr(errors):
                code = main(["--file", str(path)], repository_factory=lambda: repository)
        self.assertEqual(code, 1)
        self.assertEqual(repository.calls, [])
        self.assertNotIn("pass", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
