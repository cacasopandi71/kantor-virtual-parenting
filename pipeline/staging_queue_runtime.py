"""Staging-only factory for queue intake; never accepts a caller-supplied DSN."""
from __future__ import annotations

import os
from urllib.parse import urlsplit
from typing import Any

from .neon_queue import QueueRepository


class StagingQueueRuntimeError(RuntimeError):
    pass


_STAGING_HOST = "ep-muddy-lab-biju22j8.c-5.ap-southeast-1.aws.neon.tech"


def build_staging_queue_repository(*, repository: Any | None = None) -> Any:
    if os.getenv("KVP_RUNTIME_ENV", "").strip().lower() != "staging":
        raise StagingQueueRuntimeError("Runtime harus secara eksplisit staging")
    if os.getenv("KVP_NEON_TARGET", "").strip().lower() != "staging":
        raise StagingQueueRuntimeError("Target database harus secara eksplisit staging")
    if os.getenv("KVP_ENABLE_STAGING_QUEUE_WRITE", "").strip().lower() != "true":
        raise StagingQueueRuntimeError("Penulisan antrean staging belum diaktifkan")
    dsn = os.getenv("NEON_DATABASE_URL", "").strip()
    if not dsn:
        raise StagingQueueRuntimeError("NEON_DATABASE_URL wajib diatur")
    try:
        parsed = urlsplit(dsn)
        hostname = (parsed.hostname or "").lower()
    except ValueError as exc:
        raise StagingQueueRuntimeError("NEON_DATABASE_URL tidak valid") from exc
    if parsed.scheme not in {"postgres", "postgresql"} or hostname != _STAGING_HOST:
        raise StagingQueueRuntimeError("NEON_DATABASE_URL bukan endpoint Neon staging yang diizinkan")
    return repository if repository is not None else QueueRepository()
