"""Lease-aware worker primitives for durable PostgreSQL outbox events.

The module is dependency-injected and performs no Drive/Neon operations at import.
A processor consumes the artifact reference and review manifest from the event
payload. It must call guard.assert_active() immediately before each external side
effect. The worker commits a Drive receipt only after processing succeeds and
the lease is still valid.
"""
from __future__ import annotations

from dataclasses import dataclass
from threading import Event, Thread
from time import monotonic
from typing import Any, Callable, Protocol


class OutboxWorkerRepository(Protocol):
    def claim_outbox_next(self, *, worker_id: str, lease_seconds: int,
                          event_types: list[str] | None = None) -> dict[str, Any] | None: ...

    def heartbeat_outbox(self, outbox_id: int, *, worker_id: str,
                         fencing_token: int, lease_seconds: int) -> dict[str, Any]: ...

    def complete_drive_handoff(self, outbox_id: int, *, worker_id: str,
                                fencing_token: int, drive_receipt: dict[str, Any]) -> dict[str, Any]: ...

    def fail_outbox(self, outbox_id: int, *, worker_id: str, fencing_token: int,
                    error: str, retry_after_seconds: int = 60) -> dict[str, Any]: ...


class OutboxLeaseLostError(RuntimeError):
    """Raised when an outbox worker can no longer prove lease ownership."""


@dataclass(frozen=True)
class OutboxWorkerConfig:
    worker_id: str
    lease_seconds: int = 90
    heartbeat_interval_seconds: float = 20.0
    retry_after_seconds: int = 60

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
        if type(self.retry_after_seconds) is not int or not 1 <= self.retry_after_seconds <= 86400:
            raise ValueError("retry_after_seconds harus 1..86400")


class OutboxLeaseGuard:
    """Renews one outbox lease and fails closed on heartbeat errors/token changes."""

    def __init__(self, repository: OutboxWorkerRepository, event: dict[str, Any],
                 config: OutboxWorkerConfig):
        self.repository = repository
        self.outbox_id = event["outbox_id"]
        self.worker_id = config.worker_id.strip()
        self.fencing_token = event["fencing_token"]
        self.lease_seconds = config.lease_seconds
        self.interval = float(config.heartbeat_interval_seconds)
        self._stop = Event()
        self._lost = Event()
        self._error: Exception | None = None
        self._last_success = monotonic()
        self._thread = Thread(
            target=self._heartbeat_loop,
            name=f"outbox-heartbeat-{self.outbox_id}",
            daemon=True,
        )

    def start(self) -> None:
        self._thread.start()

    def _heartbeat_loop(self) -> None:
        while not self._stop.wait(self.interval):
            try:
                renewed = self.repository.heartbeat_outbox(
                    self.outbox_id, worker_id=self.worker_id,
                    fencing_token=self.fencing_token, lease_seconds=self.lease_seconds,
                )
                if renewed.get("fencing_token") != self.fencing_token:
                    raise OutboxLeaseLostError("Fencing token outbox berubah")
                self._last_success = monotonic()
            except Exception as exc:
                self._error = exc
                self._lost.set()
                return

    def assert_active(self) -> None:
        if monotonic() - self._last_success >= self.lease_seconds:
            self._error = self._error or TimeoutError("Lease outbox lokal kedaluwarsa")
            self._lost.set()
        if self._lost.is_set():
            raise OutboxLeaseLostError("Lease outbox hilang; hentikan side effect") from self._error

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=max(1.0, self.interval * 2))
        if self._thread.is_alive():
            self._error = TimeoutError("Thread heartbeat outbox tidak berhenti")
            self._lost.set()


def run_outbox_once(
    repository: OutboxWorkerRepository,
    config: OutboxWorkerConfig,
    process_event: Callable[[dict[str, Any], OutboxLeaseGuard], dict[str, Any]],
    *,
    event_types: list[str] | None = None,
) -> dict[str, Any] | None:
    """Claim and process at most one event; never finalize with a stale lease."""
    worker_id = config.worker_id.strip()
    event = repository.claim_outbox_next(
        worker_id=worker_id, lease_seconds=config.lease_seconds,
        event_types=event_types,
    )
    if event is None:
        return None
    if type(event.get("outbox_id")) is not int or type(event.get("fencing_token")) is not int:
        raise RuntimeError("Repository mengembalikan outbox_id/fencing_token tidak valid")

    guard = OutboxLeaseGuard(repository, event, config)
    guard.start()
    try:
        try:
            receipt = process_event(event, guard)
            if not isinstance(receipt, dict):
                raise TypeError("process_event harus mengembalikan objek/dict receipt")
        except Exception as exc:
            guard.stop()
            guard.assert_active()
            repository.fail_outbox(
                event["outbox_id"], worker_id=worker_id,
                fencing_token=event["fencing_token"],
                error=f"{type(exc).__name__}: {exc}",
                retry_after_seconds=config.retry_after_seconds,
            )
            raise
        guard.stop()
        guard.assert_active()
        return repository.complete_drive_handoff(
            event["outbox_id"], worker_id=worker_id,
            fencing_token=event["fencing_token"], drive_receipt=receipt,
        )
    finally:
        guard.stop()
