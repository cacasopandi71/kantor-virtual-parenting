""""Fail-closed staging-only composition for Neon render/QC workers.

Importing this module is inert. No production endpoint can be selected through
environment variables: the writable staging database hostname and artifact
bucket are pinned here. Execution requires an explicit staging opt-in.
"""
from __future__ import annotations

import os
from urllib.parse import urlsplit
from typing import Any, Callable

from pipeline.artifacts import NeonArtifactStore
from pipeline.neon_queue import QueueRepository
from pipeline.neon_worker_runtime import build_neon_render_worker
from pipeline.worker import WorkerConfig


class StagingRenderRuntimeConfigError(RuntimeError):
    """Staging render worker configuration is incomplete or unsafe."""


_STAGING_NEON_DATABASE_HOST = "ep-muddy-lab-biju22j8.c-5.ap-southeast-1.aws.neon.tech"
_STAGING_BUCKET = "kvp-staging-artifacts"
_STAGING_S3_ENDPOINT = "https://br-green-bread-bizztdvg.storage.c-5.ap-southeast-1.aws.neon.tech"
_STAGING_S3_REGION = "ap-southeast-1"


def _required(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise StagingRenderRuntimeConfigError(f"{name} wajib diatur")
    return value


def _validate_staging_target() -> None:
    if _required("KVP_RUNTIME_ENV").lower() != "staging":
        raise StagingRenderRuntimeConfigError("Runtime harus secara eksplisit staging")
    if _required("KVP_NEON_TARGET").lower() != "staging":
        raise StagingRenderRuntimeConfigError("Target database harus secara eksplisit staging")
    dsn = _required("NEON_DATABASE_URL")
    try:
        parsed = urlsplit(dsn)
        hostname = (parsed.hostname or "").lower()
    except ValueError as exc:
        raise StagingRenderRuntimeConfigError("NEON_DATABASE_URL tidak valid") from exc
    if parsed.scheme not in {"postgres", "postgresql"} or hostname != _STAGING_NEON_DATABASE_HOST:
        raise StagingRenderRuntimeConfigError(
            "NEON_DATABASE_URL bukan endpoint writable Neon staging yang diizinkan"
        )
    if _required("NEON_ARTIFACTS_BUCKET") != _STAGING_BUCKET:
        raise StagingRenderRuntimeConfigError("Bucket harus kvp-staging-artifacts")
    if _required("AWS_ENDPOINT_URL_S3").rstrip("/") != _STAGING_S3_ENDPOINT:
        raise StagingRenderRuntimeConfigError("Endpoint Object Storage bukan endpoint branch staging yang dipatok")
    if _required("AWS_REGION") != _STAGING_S3_REGION:
        raise StagingRenderRuntimeConfigError("Region Object Storage bukan region branch staging yang dipatok")


def build_staging_render_worker(
    *,
    repository: Any | None = None,
    artifact_store: Any | None = None,
    render_options: dict[str, Any] | None = None,
    render_qc: Callable[[dict[str, Any], Any], dict[str, Any]] | None = None,
):
    """Build a staging render worker without claiming a job or performing I/O."""
    if _required("KVP_ENABLE_STAGING_RENDER_WORKER").lower() != "true":
        raise StagingRenderRuntimeConfigError("Opt-in worker staging belum diaktifkan")
    _validate_staging_target()
    try:
        config = WorkerConfig(
            worker_id=_required("NEON_RENDER_WORKER_ID"),
            lease_seconds=int(os.getenv("NEON_RENDER_LEASE_SECONDS", "1800")),
            heartbeat_interval_seconds=float(os.getenv("NEON_RENDER_HEARTBEAT_SECONDS", "30")),
        )
    except (TypeError, ValueError) as exc:
        raise StagingRenderRuntimeConfigError("Konfigurasi lease/heartbeat tidak valid") from exc

    repo = repository if repository is not None else QueueRepository()
    store = artifact_store if artifact_store is not None else NeonArtifactStore.from_env(_STAGING_BUCKET)
    return build_neon_render_worker(
        repo, store, config, render_options=render_options, render_qc=render_qc
    )


def run_staging_render_once(
    batch_id: str,
    *,
    repository: Any | None = None,
    artifact_store: Any | None = None,
    render_options: dict[str, Any] | None = None,
    render_qc: Callable[[dict[str, Any], Any], dict[str, Any]] | None = None,
):
    """Claim and process at most one QC job from a staging batch."""
    worker = build_staging_render_worker(
        repository=repository,
        artifact_store=artifact_store,
        render_options=render_options,
        render_qc=render_qc,
    )
    return worker(batch_id)
