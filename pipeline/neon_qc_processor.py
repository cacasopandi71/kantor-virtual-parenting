"""Queue worker processor for the render/QC -> Neon artifact boundary.

The injected render_qc callback performs one job's research/render/technical-QC
work and returns a local MP4 plus a QC manifest. This module deliberately has
no Google Drive, YouTube, GitHub, or CEO-approval integration. QueueRepository
.complete() atomically records qc_passed and creates the durable Drive outbox
event; a separate outbox worker owns that later handoff.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Callable


class NeonQCProcessorError(RuntimeError):
    """Invalid or incomplete render/QC output; safe to retry only by policy."""


def build_neon_qc_processor(
    render_qc: Callable[[dict[str, Any], Any], dict[str, Any]],
    artifact_store: Any,
) -> Callable[[dict[str, Any], Any], dict[str, Any]]:
    """Build a fenced processor that stores a QC-passed MP4 in Neon Object Storage.

    The callback contract is intentionally explicit:
      - receives the claimed job and LeaseGuard;
      - returns video_path, manifest (with manifest.id == job.job_id),
        qc_passed=True, and qc (a JSON-serializable evidence object);
      - does not upload to Drive, publish, or write a CEO-waiting manifest.

    An upload that finishes after lease loss may leave an unreferenced,
    content-addressed object. Retrying is safe: NeonArtifactStore reuses only
    an object whose content and metadata match exactly.
    """
    if not callable(render_qc):
        raise TypeError("render_qc harus berupa callable")
    if not callable(getattr(artifact_store, "put_file", None)):
        raise TypeError("artifact_store harus menyediakan put_file()")

    def process(job: dict[str, Any], guard: Any) -> dict[str, Any]:
        if not isinstance(job, dict):
            raise NeonQCProcessorError("Claim job harus berupa objek")
        batch_id, job_id = job.get("batch_id"), job.get("job_id")
        if not isinstance(batch_id, str) or not batch_id.strip():
            raise NeonQCProcessorError("batch_id pada claim tidak valid")
        if not isinstance(job_id, str) or not job_id.strip():
            raise NeonQCProcessorError("job_id pada claim tidak valid")

        guard.assert_active()
        output = render_qc(job, guard)
        guard.assert_active()
        if not isinstance(output, dict):
            raise NeonQCProcessorError("render_qc harus mengembalikan objek")
        if output.get("qc_passed") is not True:
            raise NeonQCProcessorError("Render/QC belum menyatakan qc_passed=True")

        manifest = output.get("manifest")
        if not isinstance(manifest, dict) or manifest.get("id") != job_id:
            raise NeonQCProcessorError("Manifest QC harus terikat pada job_id yang diklaim")
        qc = output.get("qc")
        if not isinstance(qc, dict):
            raise NeonQCProcessorError("Bukti QC harus berupa objek")
        video_path = output.get("video_path")
        if not isinstance(video_path, (str, Path)):
            raise NeonQCProcessorError("video_path wajib berupa path lokal")
        video_path = Path(video_path)
        if not video_path.is_file() or video_path.stat().st_size <= 0:
            raise NeonQCProcessorError("Video QC tidak ditemukan atau kosong")

        guard.assert_active()
        artifact = artifact_store.put_file(
            video_path,
            batch_id=batch_id,
            job_id=job_id,
            artifact_type="video",
            content_type="video/mp4",
        )
        guard.assert_active()
        if hasattr(artifact, "to_dict"):
            artifact = artifact.to_dict()
        if not isinstance(artifact, dict):
            raise NeonQCProcessorError("Artifact store tidak mengembalikan referensi objek")
        required = {"uri", "bucket", "key", "sha256", "md5", "size", "content_type"}
        if not required.issubset(artifact):
            raise NeonQCProcessorError("Referensi artefak Neon tidak lengkap")
        text_fields = ("uri", "bucket", "key", "sha256", "md5", "content_type")
        if any(not isinstance(artifact[key], str) or not artifact[key].strip()
               for key in text_fields):
            raise NeonQCProcessorError("Metadata teks artefak Neon tidak valid")
        if (type(artifact["size"]) is not int or artifact["size"] <= 0
                or artifact["content_type"] != "video/mp4"
                or len(artifact["sha256"]) != 64
                or any(char not in "0123456789abcdef" for char in artifact["sha256"])
                or len(artifact["md5"]) != 32
                or any(char not in "0123456789abcdef" for char in artifact["md5"])
                or artifact["uri"] != f"s3://{artifact['bucket']}/{artifact['key']}"
                or not artifact["key"].startswith(f"jobs/{batch_id}/{job_id}/video/")):
            raise NeonQCProcessorError("Metadata/checksum/key artefak video tidak valid")

        # Do not include local paths or arbitrary callback output in the DB result.
        return {
            "qc_passed": True,
            "qc": qc,
            "manifest": manifest,
            "artifact_type": "video",
            "artifact_ref": {key: artifact[key] for key in sorted(required)},
        }

    return process
