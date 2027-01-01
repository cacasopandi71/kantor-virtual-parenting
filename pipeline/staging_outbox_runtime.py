"""Explicitly opt-in staging composition for the Neon outbox Drive worker.

Importing this module is inert. Building the worker validates staging-only
configuration; no database or Drive request is made until run_staging_once().
"""
from __future__ import annotations

import os
from typing import Any
from urllib.parse import urlsplit

from pipeline.artifacts import NeonArtifactStore
from pipeline.neon_queue import QueueRepository
from pipeline.outbox_drive import build_drive_handoff_processor
from pipeline.outbox_worker import OutboxWorkerConfig, run_outbox_once


class StagingRuntimeConfigError(RuntimeError):
    """Staging worker configuration is incomplete or unsafe."""


# Pin the writable endpoint returned by Neon for branch br-green-bread-bizztdvg.
# Do not replace this with a user-controlled env var: that would recreate the
# risk of a "staging" label pointing at a production database.
_STAGING_NEON_DATABASE_HOST = "ep-muddy-lab-biju22j8.c-5.ap-southeast-1.aws.neon.tech"
_STAGING_S3_ENDPOINT = "https://br-green-bread-bizztdvg.storage.c-5.ap-southeast-1.aws.neon.tech"
_STAGING_S3_REGION = "ap-southeast-1"


def _required(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise StagingRuntimeConfigError(f"{name} wajib diatur")
    return value


def _validate_staging_database_url() -> None:
    dsn = _required("NEON_DATABASE_URL")
    try:
        parsed = urlsplit(dsn)
        hostname = (parsed.hostname or "").lower()
    except ValueError as exc:
        raise StagingRuntimeConfigError("NEON_DATABASE_URL tidak valid") from exc
    if parsed.scheme not in {"postgres", "postgresql"} or hostname != _STAGING_NEON_DATABASE_HOST:
        raise StagingRuntimeConfigError(
            "NEON_DATABASE_URL tidak menunjuk ke endpoint writable Neon staging yang diizinkan"
        )


def build_staging_outbox_worker(
    *,
    repository: Any | None = None,
    artifact_store: Any | None = None,
    drive: Any | None = None,
):
    """Compose staging-only worker dependencies without performing I/O.

    Dependencies may be injected by tests. The real adapters are lazy with
    respect to network operations; no SQL or Drive call occurs in this factory.
    """
    if _required("KVP_RUNTIME_ENV").lower() != "staging":
        raise StagingRuntimeConfigError("Worker ini hanya boleh dijalankan pada staging")
    if _required("KVP_ENABLE_STAGING_DRIVE_HANDOFF").lower() != "true":
        raise StagingRuntimeConfigError("Aktivasi staging Drive handoff belum diizinkan")

    if _required("KVP_NEON_TARGET").lower() != "staging":
        raise StagingRuntimeConfigError("Database target harus secara eksplisit staging")
    _validate_staging_database_url()

    bucket = _required("NEON_ARTIFACTS_BUCKET")
    if bucket != "kvp-staging-artifacts":
        raise StagingRuntimeConfigError("Bucket harus kvp-staging-artifacts")
    if _required("AWS_ENDPOINT_URL_S3").rstrip("/") != _STAGING_S3_ENDPOINT:
        raise StagingRuntimeConfigError("Endpoint Object Storage bukan endpoint branch staging yang dipatok")
    if _required("AWS_REGION") != _STAGING_S3_REGION:
        raise StagingRuntimeConfigError("Region Object Storage bukan region branch staging yang dipatok")

    waiting_folder_id = _required("DRIVE_WAITING_FOLDER_ID")
    worker_id = _required("NEON_OUTBOX_WORKER_ID")
    try:
        lease_seconds = int(os.getenv("NEON_OUTBOX_LEASE_SECONDS", "90"))
        heartbeat_seconds = float(os.getenv("NEON_OUTBOX_HEARTBEAT_SECONDS", "20"))
        retry_seconds = int(os.getenv("NEON_OUTBOX_RETRY_SECONDS", "60"))
        config = OutboxWorkerConfig(
            worker_id=worker_id,
            lease_seconds=lease_seconds,
            heartbeat_interval_seconds=heartbeat_seconds,
            retry_after_seconds=retry_seconds,
        )
    except (TypeError, ValueError) as exc:
        raise StagingRuntimeConfigError("Konfigurasi lease/heartbeat/retry tidak valid") from exc

    repo = repository if repository is not None else QueueRepository()
    store = artifact_store if artifact_store is not None else NeonArtifactStore.from_env(bucket)
    if drive is not None:
        drive_client = drive
    else:
        # Import the HTTP-backed adapter only when constructing a real runtime.
        from pipeline.drive import DriveAppsScript
        drive_client = DriveAppsScript()
    processor = build_drive_handoff_processor(store, drive_client, waiting_folder_id)
    return repo, config, processor


def run_staging_once(
    *,
    repository: Any | None = None,
    artifact_store: Any | None = None,
    drive: Any | None = None,
) -> dict[str, Any] | None:
    """Process at most one Drive review event after explicit staging opt-in."""
    repo, config, processor = build_staging_outbox_worker(
        repository=repository, artifact_store=artifact_store, drive=drive,
    )
    return run_outbox_once(
        repo, config, processor, event_types=["drive_review_handoff"],
    )
