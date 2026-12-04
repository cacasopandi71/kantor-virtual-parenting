from __future__ import annotations

import hashlib
import os
import tempfile
import unittest
from pathlib import Path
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


    def test_full_intake_render_qc_artifact_and_drive_handoff_with_fakes(self):
        video_bytes = b"synthetic lifecycle render mp4"

        class LifecycleRepository(FakeRepository):
            def __init__(self):
                super().__init__()
                self.job_claimed = False
                self.outbox_claimed = False
                self.job_completed = None
                self.outbox_completed = None
                self.job_failed = []
                self.outbox_failed = []

            def create_batch(self, jobs, *, batch_id=None, max_jobs=3):
                self.created.append((jobs, batch_id, max_jobs))
                return {"batch_id": "batch-e2e", "jobs": [{"job_id": "job-e2e", "status": "queued"}]}

            def claim_next(self, batch_id, *, worker_id, lease_seconds):
                if self.job_claimed:
                    return None
                self.job_claimed = True
                return {"batch_id": batch_id, "job_id": "job-e2e", "fencing_token": 1}

            def heartbeat(self, batch_id, job_id, *, worker_id, fencing_token, lease_seconds):
                return {"fencing_token": fencing_token}

            def complete(self, batch_id, job_id, result, *, worker_id, fencing_token):
                self.job_completed = result
                self.outbox_event = {
                    "outbox_id": 91,
                    "fencing_token": 1,
                    "event_type": "drive_review_handoff",
                    "job_id": job_id,
                    "created_at": "2026-12-04T10:00:00+07:00",
                    "payload": {
                        "qc_passed": result["qc_passed"],
                        "artifact_type": result["artifact_type"],
                        "artifact_ref": result["artifact_ref"],
                        "manifest": result["manifest"],
                    },
                }
                return {"batch_id": batch_id, "job_id": job_id, "status": "qc_passed"}

            def fail(self, batch_id, job_id, error, *, worker_id, fencing_token):
                self.job_failed.append(error)

            def claim_outbox_next(self, *, worker_id, lease_seconds, event_types=None):
                if self.outbox_claimed or not hasattr(self, "outbox_event"):
                    return None
                if event_types != ["drive_review_handoff"]:
                    raise AssertionError("outbox worker must claim only Drive review handoff")
                self.outbox_claimed = True
                return self.outbox_event

            def heartbeat_outbox(self, outbox_id, *, worker_id, fencing_token, lease_seconds):
                return {"fencing_token": fencing_token}

            def complete_drive_handoff(self, outbox_id, *, worker_id, fencing_token, drive_receipt):
                self.outbox_completed = drive_receipt
                return {"outbox_id": outbox_id, "status": "delivered", "drive_receipt": drive_receipt}

            def fail_outbox(self, outbox_id, *, worker_id, fencing_token, error, retry_after_seconds=60):
                self.outbox_failed.append(error)

        class LifecycleArtifactStore:
            def __init__(self):
                self.objects = {}

            def put_file(self, path, *, batch_id, job_id, artifact_type, content_type):
                data = Path(path).read_bytes()
                sha = hashlib.sha256(data).hexdigest()
                md5 = hashlib.md5(data, usedforsecurity=False).hexdigest()
                key = f"jobs/{batch_id}/{job_id}/video/{sha}"
                self.objects[key] = data
                return {
                    "uri": f"s3://kvp-staging-artifacts/{key}",
                    "bucket": "kvp-staging-artifacts",
                    "key": key,
                    "sha256": sha,
                    "md5": md5,
                    "size": len(data),
                    "content_type": content_type,
                }

            def get_file(self, artifact_ref, destination):
                Path(destination).write_bytes(self.objects[artifact_ref["key"]])

        class LifecycleDrive:
            def __init__(self):
                self.uploads = []

            def unggah(self, path, folder, name, description="", guard=None):
                data = Path(path).read_bytes()
                file_id = f"drive-{len(self.uploads) + 1}"
                md5 = hashlib.md5(data, usedforsecurity=False).hexdigest()
                self.uploads.append((name, folder, data))
                return {"id": file_id, "md5": md5, "reused": False}

        manifest = {
            "id": "job-e2e",
            "title": "Uji lifecycle staging",
            "stage": "arsip",
            "status": "ok",
            "updated_at": "2026-12-04T10:00:00+07:00",
            "production": {
                "script_sha256": "a" * 64,
                "llm_provider": "test",
                "tts_provider": "test",
                "music_id": "music",
                "credits": "licensed",
                "qa": {"kehangatan": 5, "akurasi": 5, "kesesuaian_usia": 5},
                "clips": [{
                    "provider": "pexels",
                    "id": "clip",
                    "url": "https://www.pexels.com/video/clip/",
                }],
            },
        }

        env = {
            "KVP_RUNTIME_ENV": "staging",
            "KVP_NEON_TARGET": "staging",
            "KVP_ENABLE_STAGING_QUEUE_WRITE": "true",
            "KVP_ENABLE_STAGING_RENDER_WORKER": "true",
            "KVP_ENABLE_STAGING_DRIVE_HANDOFF": "true",
            "NEON_DATABASE_URL": "postgresql://user:pass@ep-muddy-lab-biju22j8.c-5.ap-southeast-1.aws.neon.tech/neondb",
            "NEON_ARTIFACTS_BUCKET": "kvp-staging-artifacts",
            "AWS_ENDPOINT_URL_S3": "https://br-green-bread-bizztdvg.storage.c-5.ap-southeast-1.aws.neon.tech",
            "AWS_REGION": "ap-southeast-1",
            "NEON_RENDER_WORKER_ID": "test-render",
            "NEON_RENDER_LEASE_SECONDS": "3",
            "NEON_RENDER_HEARTBEAT_SECONDS": "0.5",
            "NEON_OUTBOX_WORKER_ID": "test-outbox",
            "NEON_OUTBOX_LEASE_SECONDS": "3",
            "NEON_OUTBOX_HEARTBEAT_SECONDS": "0.5",
            "NEON_OUTBOX_RETRY_SECONDS": "1",
            "DRIVE_WAITING_FOLDER_ID": "fake-waiting-folder",
        }
        repo, store, drive = LifecycleRepository(), LifecycleArtifactStore(), LifecycleDrive()

        with tempfile.TemporaryDirectory() as tmp:
            video_path = Path(tmp) / "render.mp4"
            video_path.write_bytes(video_bytes)

            def render_qc(job, guard):
                guard.assert_active()
                return {
                    "video_path": str(video_path),
                    "qc_passed": True,
                    "qc": {"video_ok": True, "audio_ok": True},
                    "manifest": manifest,
                }

            with patch.dict(os.environ, env, clear=True):
                result = run_staging_lifecycle_once(
                    intake_payload={"jobs": [{"topic": "uji lifecycle"}]},
                    repository=repo,
                    artifact_store=store,
                    drive=drive,
                    render_qc=render_qc,
                )

        self.assertEqual(result["batch_id"], "batch-e2e")
        self.assertEqual(result["phases"]["render_qc"]["status"], "qc_passed")
        self.assertEqual(result["phases"]["drive_outbox"]["status"], "delivered")
        self.assertEqual(len(store.objects), 1)
        self.assertEqual([upload[0] for upload in drive.uploads], ["job-e2e.mp4", "job-e2e.json"])
        self.assertEqual(repo.job_completed["artifact_type"], "video")
        self.assertEqual(repo.outbox_completed["manifest_id"], "job-e2e")
        self.assertEqual(repo.job_failed, [])
        self.assertEqual(repo.outbox_failed, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
