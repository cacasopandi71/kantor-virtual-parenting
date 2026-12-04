"""Explicit composition root for one Neon render/QC worker invocation.

No clients are created at import time. Callers inject the already-configured
QueueRepository and NeonArtifactStore so staging/production credentials remain
environment-specific and tests stay fully offline.
"""
from __future__ import annotations

from functools import partial
from typing import Any, Callable

from .neon_qc_processor import build_neon_qc_processor
from .neon_render_qc import render_qc_job
from .worker import WorkerConfig, run_once


def build_neon_render_worker(
    repository: Any,
    artifact_store: Any,
    config: WorkerConfig,
    *,
    render_options: dict[str, Any] | None = None,
    render_qc: Callable[[dict[str, Any], Any], dict[str, Any]] | None = None,
) -> Callable[[str], dict[str, Any] | None]:
    """Return a callable that claims and processes at most one job in a batch.

    render_qc is an optional injection seam for deterministic offline tests;
    normal staging/production callers use the real render_qc_job implementation.
    """
    render_callback = render_qc or partial(render_qc_job, **(render_options or {}))
    processor = build_neon_qc_processor(render_callback, artifact_store)

    def run_batch_once(batch_id: str) -> dict[str, Any] | None:
        if not isinstance(batch_id, str) or not batch_id.strip():
            raise ValueError("batch_id wajib berupa teks non-kosong")
        return run_once(repository, batch_id.strip(), config, processor)

    return run_batch_once
