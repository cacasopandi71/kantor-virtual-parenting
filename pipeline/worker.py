"""Lease-aware queue worker primitives.

This module is repository-agnostic: it does not import Neon configuration or
open database connections. Production side-effect callbacks must call
LeaseGuard.assert_active() immediately before every external mutation.
"""
from __future__ import annotations

from dataclasses import dataclass
from threading import Event, Thread
from time import monotonic
from typing import Any, Callable, Protocol


class QueueWorkerRepository(Protocol):
    """Minimum repository surface required by one queue worker."""

    def claim_next(self, batch_id: str, *, worker_id: str,
                   lease_seconds: int) -> dict[str, Any] | None: ...

    def heartbeat(self, batch_id: str, job_id: str, *, worker_id: str,
                  fencing_token: int, lease_seconds: int) -> dict[str, Any]: ...

    def complete(self, batch_id: str, job_id: str, result: dict[str, Any], *,
                 worker_id: str, fencing_token: int) -> dict[str, Any]: ...

    def fail(self, batch_id: str, job_id: str, error: str, *,
             worker_id: str, fencing_token: int) -> dict[str, Any]: ...


class LeaseLostError(RuntimeError):
    """Raised when the worker can no longer prove ownership of its lease."""


@dataclass(frozen=True)
class WorkerConfig:
    worker_id: str
    lease_seconds: int = 90
    heartbeat_interval_seconds: float = 20.0

    def __post_init__(self) -> None:
        if not isinstance(self.worker_id, str) or not self.worker_id.strip():
            raise ValueError("worker_id wajib berupa teks non-kosong")
        if type(self.lease_seconds) is not int or self.lease_seconds < 3:
            raise ValueError("lease_seconds minimal 3 detik")
        if (isinstance(self.heartbeat_interval_seconds, bool)
                or not isinstance(self.heartbeat_interval_seconds, (int, float))
                or self.heartbeat_interval_seconds <= 0
                or self.heartbeat_interval_seconds >= self.lease_seconds / 3):
            raise ValueError("heartbeat_interval_seconds harus positif dan kurang dari sepertiga lease")


class LeaseGuard:
    """Renews one claim in the background and fails closed on any heartbeat error."""

    def __init__(self, repository: QueueWorkerRepository, batch_id: str,
                 job: dict[str, Any], config: WorkerConfig):
        self.repository = repository
        self.batch_id = batch_id
        self.job_id = job["job_id"]
        self.worker_id = config.worker_id.strip()
        self.fencing_token = job["fencing_token"]
        self.lease_seconds = config.lease_seconds
        self.interval = float(config.heartbeat_interval_seconds)
        self._stop = Event()
        self._lost = Event()
        self._error: Exception | None = None
        self._last_success = monotonic()
        self._thread = Thread(
            target=self._heartbeat_loop,
            name=f"queue-heartbeat-{self.job_id}",
            daemon=True,
        )

    def start(self) -> None:
        self._thread.start()

    def _heartbeat_loop(self) -> None:
        while not self._stop.wait(self.interval):
            try:
                renewed = self.repository.heartbeat(
                    self.batch_id,
                    self.job_id,
                    worker_id=self.worker_id,
                    fencing_token=self.fencing_token,
                    lease_seconds=self.lease_seconds,
                )
                if renewed.get("fencing_token") != self.fencing_token:
                    raise LeaseLostError("Fencing token berubah saat heartbeat")
                self._last_success = monotonic()
            except Exception as exc:
                self._error = exc
                self._lost.set()
                return

    def assert_active(self) -> None:
        if monotonic() - self._last_success >= self.lease_seconds:
            self._error = self._error or TimeoutError("Batas lease lokal terlampaui tanpa heartbeat terkonfirmasi")
            self._lost.set()
        if self._lost.is_set():
            raise LeaseLostError("Worker kehilangan lease; side effect harus dihentikan") from self._error

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=max(1.0, self.interval * 2))
        if self._thread.is_alive():
            self._error = TimeoutError("Thread heartbeat tidak berhenti dengan aman")
            self._lost.set()


def run_once(repository: QueueWorkerRepository, batch_id: str,
             config: WorkerConfig,
             process_job: Callable[[dict[str, Any], LeaseGuard], dict[str, Any]]) -> dict[str, Any] | None:
    """Claim and process at most one job.

    The processor receives a LeaseGuard and must assert it immediately before
    each external side effect. A stale worker never calls complete() or fail().
    Returns None when no job is available; otherwise returns the repository's
    completed job record.
    """
    claimed = repository.claim_next(
        batch_id,
        worker_id=config.worker_id.strip(),
        lease_seconds=config.lease_seconds,
    )
    if claimed is None:
        return None
    if not claimed.get("job_id") or type(claimed.get("fencing_token")) is not int:
        raise RuntimeError("Repository mengembalikan claim tanpa job_id/fencing_token yang valid")

    guard = LeaseGuard(repository, batch_id, claimed, config)
    guard.start()
    try:
        try:
            result = process_job(claimed, guard)
            if not isinstance(result, dict):
                raise TypeError("process_job harus mengembalikan objek/dict")
        except Exception as exc:
            guard.stop()
            guard.assert_active()
            repository.fail(
                batch_id,
                claimed["job_id"],
                f"{type(exc).__name__}: {exc}",
                worker_id=config.worker_id.strip(),
                fencing_token=claimed["fencing_token"],
            )
            raise
        guard.stop()
        guard.assert_active()
        return repository.complete(
            batch_id,
            claimed["job_id"],
            result,
            worker_id=config.worker_id.strip(),
            fencing_token=claimed["fencing_token"],
        )
    finally:
        guard.stop()
