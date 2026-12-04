"""Composition helpers that persist QC-passed outputs before queue completion.

These helpers are dependency-injected: importing them never creates Neon clients,
opens a database connection, or performs storage/Drive operations.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable, Protocol


class ArtifactWriter(Protocol):
    def put_file(
        self, path: str | Path, *, batch_id: str, job_id: str,
        artifact_type: str, content_type: str,
    ) -> Any: ...


def build_qc_artifact_processor(
    artifact_store: ArtifactWriter,
    batch_id: str,
    render_and_qc: Callable[[dict[str, Any], Any], dict[str, Any]],
    *,
    content_type: str = "video/mp4",
) -> Callable[[dict[str, Any], Any], dict[str, Any]]:
    """Return a worker processor that uploads a validated QC result durably.

    render_and_qc receives (job, lease_guard). It must call
    lease_guard.assert_active() before each external side effect it performs.
    The wrapper independently checks ownership immediately before and after
    the object-storage write. Queue completion is left to run_once(), so a
    lost lease can never commit a stale result.
    """
    if not isinstance(batch_id, str) or not batch_id.strip():
        raise ValueError("batch_id wajib berupa teks non-kosong")
    if not isinstance(content_type, str) or "/" not in content_type:
        raise ValueError("content_type tidak valid")
    if not callable(render_and_qc):
        raise TypeError("render_and_qc harus callable")

    normalized_batch_id = batch_id.strip()

    def process(job: dict[str, Any], guard: Any) -> dict[str, Any]:
        job_id = job.get("job_id")
        if not isinstance(job_id, str) or not job_id.strip():
            raise ValueError("job tidak memiliki job_id valid")

        produced = render_and_qc(job, guard)
        if not isinstance(produced, dict):
            raise TypeError("render_and_qc harus mengembalikan dict")
        if produced.get("qc_passed") is not True:
            raise RuntimeError("Artefak tidak boleh disimpan sebelum QC teknis lulus")
        manifest = produced.get("manifest")
        if not isinstance(manifest, dict) or manifest.get("id") != job_id:
            raise RuntimeError("Manifest review wajib memiliki id yang sama dengan job")
        try:
            json.dumps(manifest, ensure_ascii=False, allow_nan=False)
        except (TypeError, ValueError) as exc:
            raise RuntimeError("Manifest review bukan objek JSON valid") from exc

        video_path = produced.get("video_path")
        if not isinstance(video_path, (str, Path)) or not Path(video_path).is_file():
            raise RuntimeError("render_and_qc tidak menghasilkan file video yang valid")

        # The upload is an external mutation; do not begin it without a live lease.
        guard.assert_active()
        artifact_ref = artifact_store.put_file(
            video_path,
            batch_id=normalized_batch_id,
            job_id=job_id,
            artifact_type="video",
            content_type=content_type,
        )
        # If ownership expired during upload, the idempotent object may remain,
        # but run_once() must not commit a result from this stale worker.
        guard.assert_active()

        result = {
            key: value for key, value in produced.items()
            if key not in {"video_path", "qc_passed"}
        }
        result.update({
            "qc_passed": True,
            "artifact_type": "video",
            "artifact_ref": artifact_ref.to_dict(),
        })
        return result

    return process
