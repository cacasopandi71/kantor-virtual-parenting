"""Single-invocation staging lifecycle composition.

The runner is inert on import. Each phase delegates to its existing fail-closed
staging runtime; no production orchestrator or implicit live execution is used.
"""
from __future__ import annotations

from typing import Any, Callable

from pipeline.staging_queue_runtime import build_staging_queue_repository
from pipeline.staging_render_runtime import run_staging_render_once
from pipeline.staging_outbox_runtime import run_staging_once


class StagingLifecycleError(RuntimeError):
    """Invalid lifecycle request or phase result."""


def run_staging_lifecycle_once(
    batch_id: str | None = None,
    *,
    intake_payload: dict[str, Any] | None = None,
    repository: Any | None = None,
    artifact_store: Any | None = None,
    drive: Any | None = None,
    render_options: dict[str, Any] | None = None,
    render_qc: Callable[[dict[str, Any], Any], dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Optionally intake a batch, then run at most one render and one outbox event.

    When intake_payload is supplied it must contain the same shape accepted by
    QueueRepository.create_batch(). The returned batch ID is then used by the
    render phase. Without intake_payload, batch_id must identify an existing
    staging batch. The repository and external adapters are injectable for
    offline integration tests.
    """
    if intake_payload is not None and batch_id is not None:
        raise StagingLifecycleError("Pilih intake_payload atau batch_id, bukan keduanya")
    if intake_payload is None and (
        not isinstance(batch_id, str) or not batch_id.strip()
    ):
        raise StagingLifecycleError("batch_id wajib untuk memproses batch yang sudah ada")
    if intake_payload is not None and (
        not isinstance(intake_payload, dict)
        or not isinstance(intake_payload.get("jobs"), list)
    ):
        raise StagingLifecycleError("intake_payload harus berupa objek dengan jobs berupa daftar")

    phases: dict[str, Any] = {"intake": None, "render_qc": None, "drive_outbox": None}
    active_batch_id = batch_id.strip() if isinstance(batch_id, str) else None

    if intake_payload is not None:
        repo = build_staging_queue_repository(repository=repository)
        intake_result = repo.create_batch(
            intake_payload["jobs"],
            batch_id=intake_payload.get("batch_id"),
            max_jobs=intake_payload.get("max_jobs", 3),
        )
        active_batch_id = intake_result.get("batch_id")
        if not isinstance(active_batch_id, str) or not active_batch_id.strip():
            raise StagingLifecycleError("Queue intake tidak mengembalikan batch_id yang valid")
        phases["intake"] = {
            "batch_id": active_batch_id,
            "job_count": len(intake_result.get("jobs", [])),
        }

    # Each worker invocation is bounded to one item. A no-op render is normal
    # when the batch has no claimable jobs; the outbox may still have work.
    phases["render_qc"] = run_staging_render_once(
        active_batch_id,
        repository=repository,
        artifact_store=artifact_store,
        render_options=render_options,
        render_qc=render_qc,
    )
    phases["drive_outbox"] = run_staging_once(
        repository=repository,
        artifact_store=artifact_store,
        drive=drive,
    )
    return {
        "status": "completed",
        "batch_id": active_batch_id,
        "phases": phases,
        "limits": {"render_jobs": 1, "drive_outbox_events": 1},
    }
