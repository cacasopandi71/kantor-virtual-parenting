"""One-job synthetic Neon staging smoke test.

Creates one isolated queue batch, processes a locally generated synthetic MP4,
uploads it only to the pinned private staging bucket, and verifies a full
download checksum. No LLM/TTS, Drive, YouTube, GitHub manifest, or CEO decision.
"""
from __future__ import annotations

import hashlib
import os
import subprocess
import tempfile
import uuid
from pathlib import Path
from urllib.parse import urlsplit

from pipeline.artifacts import NeonArtifactStore
from pipeline.neon_queue import QueueRepository
from pipeline.staging_render_runtime import run_staging_render_once

STAGING_HOST = "ep-muddy-lab-biju22j8.c-5.ap-southeast-1.aws.neon.tech"
STAGING_BUCKET = "kvp-staging-artifacts"
STAGING_S3_ENDPOINT = "https://br-green-bread-bizztdvg.storage.c-5.ap-southeast-1.aws.neon.tech"
STAGING_S3_REGION = "ap-southeast-1"


def require_staging() -> None:
    dsn = os.environ["NEON_DATABASE_URL"]
    parsed = urlsplit(dsn)
    if parsed.scheme not in {"postgres", "postgresql"} or parsed.hostname != STAGING_HOST:
        raise RuntimeError("Fail closed: database endpoint bukan Neon staging yang dipatok")
    if os.environ.get("NEON_ARTIFACTS_BUCKET") != STAGING_BUCKET:
        raise RuntimeError("Fail closed: bucket bukan kvp-staging-artifacts")
    if os.environ.get("AWS_ENDPOINT_URL_S3", "").rstrip("/") != STAGING_S3_ENDPOINT:
        raise RuntimeError("Fail closed: S3 endpoint bukan endpoint branch staging yang dipatok")
    if os.environ.get("AWS_REGION") != STAGING_S3_REGION:
        raise RuntimeError("Fail closed: region Object Storage bukan region staging yang dipatok")
    if os.environ.get("KVP_RUNTIME_ENV") != "staging" or os.environ.get("KVP_NEON_TARGET") != "staging":
        raise RuntimeError("Fail closed: runtime/target bukan staging")


def main() -> None:
    require_staging()
    with tempfile.TemporaryDirectory(prefix="kvp-neon-staging-smoke-") as tmp:
        video = Path(tmp) / "synthetic-smoke.mp4"
        subprocess.run(
            [
                "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                "-f", "lavfi", "-i", "color=c=blue:s=640x360:r=24",
                "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
                "-t", "2", "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                "-c:a", "aac", str(video),
            ],
            check=True,
        )
        if not video.is_file() or video.stat().st_size <= 0:
            raise RuntimeError("FFmpeg tidak menghasilkan video sintetis")

        batch_id = "stg-smoke-" + uuid.uuid4().hex[:20]
        job_id = "stg-job-" + uuid.uuid4().hex[:20]
        repository = QueueRepository()
        repository.create_batch(
            [{
                "job_id": job_id,
                "topic": "Synthetic staging render and object-storage verification",
                "pillar": "staging-smoke-test",
                "age": "synthetic",
            }],
            batch_id=batch_id,
            max_jobs=1,
        )
        artifact_store = NeonArtifactStore.from_env(STAGING_BUCKET)

        def synthetic_render_qc(job, guard):
            guard.assert_active()
            if job.get("job_id") != job_id or job.get("topic") != "Synthetic staging render and object-storage verification":
                raise RuntimeError("Claimed job tidak cocok dengan batch sintetis")
            return {
                "video_path": str(video),
                "manifest": {"id": job_id, "kind": "synthetic-staging-smoke"},
                "qc_passed": True,
                "qc": {
                    "mode": "synthetic",
                    "video_nonempty": True,
                    "ffmpeg_generated": True,
                    "external_providers_used": False,
                    "drive_upload": False,
                    "youtube_publish": False,
                },
            }

        completed = run_staging_render_once(
            batch_id,
            repository=repository,
            artifact_store=artifact_store,
            render_qc=synthetic_render_qc,
        )
        if not isinstance(completed, dict):
            raise RuntimeError("Worker tidak mengembalikan hasil job selesai")

        job = repository.get_job(batch_id, job_id)
        if job.get("status") != "qc_passed":
            raise RuntimeError(f"Status akhir bukan qc_passed: {job.get('status')!r}")
        result = job.get("result")
        if not isinstance(result, dict) or result.get("qc_passed") is not True:
            raise RuntimeError("Hasil QC tidak tersimpan pada job")
        artifact_ref = result.get("artifact_ref")
        if not isinstance(artifact_ref, dict) or artifact_ref.get("bucket") != STAGING_BUCKET:
            raise RuntimeError("Referensi artefak bukan bucket staging yang dipatok")

        downloaded = Path(tmp) / "verified-download.mp4"
        artifact_store.get_file(artifact_ref, downloaded)
        original_sha = hashlib.sha256(video.read_bytes()).hexdigest()
        downloaded_sha = hashlib.sha256(downloaded.read_bytes()).hexdigest()
        if original_sha != downloaded_sha or original_sha != artifact_ref.get("sha256"):
            raise RuntimeError("Checksum SHA-256 hasil unduh tidak cocok")

        print("SMOKE_TEST=PASS")
        print(f"BATCH_ID={batch_id}")
        print(f"JOB_ID={job_id}")
        print(f"JOB_STATUS={job.get('status')}")
        print(f"ARTIFACT_BUCKET={artifact_ref['bucket']}")
        print(f"ARTIFACT_KEY={artifact_ref['key']}")
        print(f"ARTIFACT_SIZE={artifact_ref['size']}")
        print(f"SHA256={original_sha}")
        print("EXTERNAL_LLM_TTS=false")
        print("DRIVE_UPLOAD=false")
        print("YOUTUBE_PUBLISH=false")


if __name__ == "__main__":
    main()
