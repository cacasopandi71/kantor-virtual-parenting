from __future__ import annotations

import unittest
from unittest.mock import patch

from pipeline.staging_lifecycle_runtime import (
    StagingLifecycleError,
    run_staging_lifecycle_once,
)


class FakeRepository:
    def __init__(self):
        self.created = []

    def create_batch(self, jobs, *, batch_id=None, max_jobs=3):
        self.created.append((jobs, batch_id, max_jobs))
        return {"batch_id": batch_id or "batch-created", "jobs": [{"job_id": "job-1"}]}


class TestStagingLifecycleRuntime(unittest.TestCase):
    def test_existing_batch_runs_render_then_outbox_with_shared_injections(self):
        repo, store, drive = FakeRepository(), object(), object()
        calls = []

        def render(batch_id, **kwargs):
            calls.append(("render", batch_id, kwargs))
            return {"status": "processed", "job_id": "job-1"}

        def outbox(**kwargs):
            calls.append(("outbox", kwargs))
            return {"status": "delivered"}

        with patch("pipeline.staging_lifecycle_runtime.run_staging_render_once", render), \
             patch("pipeline.staging_lifecycle_runtime.run_staging_once", outbox):
            result = run_staging_lifecycle_once(
                "batch-existing", repository=repo, artifact_store=store, drive=drive,
            )

        self.assertEqual([item[0] for item in calls], ["render", "outbox"])
        self.assertEqual(calls[0][1], "batch-existing")
        self.assertIs(calls[0][2]["repository"], repo)
        self.assertIs(calls[0][2]["artifact_store"], store)
        self.assertIs(calls[1][1]["repository"], repo)
        self.assertIs(calls[1][1]["drive"], drive)
        self.assertEqual(result["batch_id"], "batch-existing")
        self.assertEqual(result["limits"], {"render_jobs": 1, "drive_outbox_events": 1})

    def test_intake_precedes_render_and_uses_created_batch_id(self):
        repo = FakeRepository()
        calls = []

        def build_repository(*, repository=None):
            calls.append(("intake", repository))
            return repository

        def render(batch_id, **kwargs):
            calls.append(("render", batch_id))
            return None

        def outbox(**kwargs):
            calls.append(("outbox", None))
            return None

        payload = {"jobs": [{"topic": "uji"}], "max_jobs": 2}
        with patch("pipeline.staging_lifecycle_runtime.build_staging_queue_repository", build_repository), \
             patch("pipeline.staging_lifecycle_runtime.run_staging_render_once", render), \
             patch("pipeline.staging_lifecycle_runtime.run_staging_once", outbox):
            result = run_staging_lifecycle_once(intake_payload=payload, repository=repo)

        self.assertEqual([item[0] for item in calls], ["intake", "render", "outbox"])
        self.assertIs(calls[0][1], repo)
        self.assertEqual(calls[1][1], "batch-created")
        self.assertEqual(repo.created, [(payload["jobs"], None, 2)])
        self.assertEqual(result["phases"]["intake"]["job_count"], 1)

    def test_rejects_ambiguous_or_missing_batch_input_before_side_effects(self):
        with self.assertRaises(StagingLifecycleError):
            run_staging_lifecycle_once()
        with self.assertRaises(StagingLifecycleError):
            run_staging_lifecycle_once("batch-1", intake_payload={"jobs": []})
        with self.assertRaises(StagingLifecycleError):
            run_staging_lifecycle_once(intake_payload={"jobs": "invalid"})

    def test_render_failure_stops_before_outbox(self):
        calls = []

        def render(*args, **kwargs):
            calls.append("render")
            raise RuntimeError("render failed")

        def outbox(**kwargs):
            calls.append("outbox")

        with patch("pipeline.staging_lifecycle_runtime.run_staging_render_once", render), \
             patch("pipeline.staging_lifecycle_runtime.run_staging_once", outbox):
            with self.assertRaisesRegex(RuntimeError, "render failed"):
                run_staging_lifecycle_once("batch-1")
        self.assertEqual(calls, ["render"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
