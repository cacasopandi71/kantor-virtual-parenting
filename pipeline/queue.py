"""Antrean batch produksi lokal, persisten, dan berurutan.

Modul ini belum dihubungkan ke orchestrator/workflow. Ia menyediakan fondasi
state machine yang aman untuk diuji sebelum integrasi produksi dilakukan.
"""
from __future__ import annotations

import json
import os
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


SCHEMA_VERSION = 1
MAX_BATCH_JOBS = 3
STATES = {
    "queued", "processing", "retry_pending", "qc_passed",
    "waiting_ceo", "approved", "rejected", "failed",
}


class QueueError(RuntimeError):
    """Kesalahan validasi atau transisi antrean."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _job_id() -> str:
    return uuid.uuid4().hex


def create_batch(
    jobs: list[dict[str, Any]],
    *,
    batch_id: str | None = None,
    max_jobs: int = MAX_BATCH_JOBS,
) -> dict[str, Any]:
    """Buat batch maksimal tiga job; setiap job diberi ID dan status awal."""
    if not isinstance(jobs, list) or not jobs:
        raise QueueError("batch harus berisi minimal satu job")
    if type(max_jobs) is not int or not 1 <= max_jobs <= MAX_BATCH_JOBS:
        raise QueueError(f"max_jobs harus antara 1 dan {MAX_BATCH_JOBS}")
    if len(jobs) > max_jobs:
        raise QueueError(f"jumlah job melebihi batas batch ({max_jobs})")

    created = _now()
    normalized = []
    seen = set()
    for item in jobs:
        if not isinstance(item, dict):
            raise QueueError("setiap job harus berupa objek")
        topic = str(item.get("topic", "")).strip()
        pillar = str(item.get("pillar", "")).strip()
        age = str(item.get("age", "2-5 tahun")).strip()
        if not topic:
            raise QueueError("topic wajib diisi")
        if not age:
            raise QueueError("age tidak boleh kosong")
        job_id = str(item.get("job_id") or _job_id()).strip()
        if not job_id or job_id in seen:
            raise QueueError("job_id kosong atau duplikat")
        seen.add(job_id)
        normalized.append({
            "job_id": job_id,
            "topic": topic,
            "pillar": pillar,
            "age": age,
            "status": "queued",
            "attempts": 0,
            "max_retries": 2,
            "created_at": created,
            "updated_at": created,
            "started_at": None,
            "attempt_started_at": None,
            "finished_at": None,
            "last_error": None,
            "result": None,
        })

    return {
        "schema_version": SCHEMA_VERSION,
        "batch_id": batch_id or _job_id(),
        "created_at": created,
        "updated_at": created,
        "max_jobs": max_jobs,
        "jobs": normalized,
    }


def validate_batch(batch: dict[str, Any]) -> None:
    if not isinstance(batch, dict) or batch.get("schema_version") != SCHEMA_VERSION:
        raise QueueError("schema antrean tidak didukung")
    jobs = batch.get("jobs")
    maximum = batch.get("max_jobs")
    if not isinstance(jobs, list) or not jobs:
        raise QueueError("batch tidak memiliki daftar jobs")
    if type(maximum) is not int or not 1 <= maximum <= MAX_BATCH_JOBS:
        raise QueueError("max_jobs tidak valid")
    if len(jobs) > maximum:
        raise QueueError("jumlah job melampaui max_jobs")
    ids = set()
    for job in jobs:
        if not isinstance(job, dict) or job.get("status") not in STATES:
            raise QueueError("job atau status tidak valid")
        job_id = job.get("job_id")
        if not isinstance(job_id, str) or not job_id or job_id in ids:
            raise QueueError("job_id kosong atau duplikat")
        ids.add(job_id)
        if type(job.get("attempts")) is not int or job["attempts"] < 0:
            raise QueueError("attempts tidak valid")
        if type(job.get("max_retries")) is not int or job["max_retries"] < 0:
            raise QueueError("max_retries tidak valid")


class QueueStore:
    """Penyimpanan JSON atomik dengan lock file untuk satu penulis pada satu waktu."""

    def __init__(self, path: str | Path, *, lock_timeout: float = 5.0):
        self.path = Path(path)
        self.lock_path = self.path.with_suffix(self.path.suffix + ".lock")
        self.lock_timeout = lock_timeout

    @contextmanager
    def _lock(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        deadline = time.monotonic() + self.lock_timeout
        fd = None
        while fd is None:
            try:
                fd = os.open(str(self.lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            except FileExistsError:
                if time.monotonic() >= deadline:
                    raise QueueError("lock antrean sedang digunakan atau tertinggal")
                time.sleep(0.05)
        try:
            os.write(fd, str(os.getpid()).encode("ascii"))
            yield
        finally:
            os.close(fd)
            try:
                self.lock_path.unlink()
            except FileNotFoundError:
                pass

    def load(self) -> dict[str, Any]:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError as exc:
            raise QueueError("file antrean belum dibuat") from exc
        except (OSError, ValueError) as exc:
            raise QueueError("file antrean tidak dapat dibaca sebagai JSON valid") from exc
        validate_batch(data)
        return data

    def save(self, batch: dict[str, Any]) -> None:
        validate_batch(batch)
        with self._lock():
            self._write_unlocked(batch)

    def _write_unlocked(self, batch: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        batch["updated_at"] = _now()
        tmp = self.path.with_name(self.path.name + f".{uuid.uuid4().hex}.tmp")
        try:
            with tmp.open("w", encoding="utf-8") as stream:
                json.dump(batch, stream, ensure_ascii=False, indent=2)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(tmp, self.path)
        finally:
            try:
                tmp.unlink()
            except FileNotFoundError:
                pass

    def create(self, jobs: list[dict[str, Any]], *, max_jobs: int = MAX_BATCH_JOBS) -> dict[str, Any]:
        batch = create_batch(jobs, max_jobs=max_jobs)
        with self._lock():
            if self.path.exists():
                raise QueueError("antrean sudah ada; buat batch baru pada file terpisah")
            self._write_unlocked(batch)
        return batch

    def claim_next(self) -> dict[str, Any] | None:
        """Ambil satu job; tidak mengklaim job kedua saat masih ada yang processing."""
        with self._lock():
            batch = self.load()
            if any(j["status"] == "processing" for j in batch["jobs"]):
                return None
            job = next((j for j in batch["jobs"] if j["status"] in {"queued", "retry_pending"}), None)
            if job is None:
                return None
            now = _now()
            job["status"] = "processing"
            job["attempts"] += 1
            job["started_at"] = job["started_at"] or now
            job["attempt_started_at"] = now
            job["updated_at"] = now
            job["last_error"] = None
            self._write_unlocked(batch)
            return dict(job)

    def complete(self, job_id: str, result: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(result, dict):
            raise QueueError("result harus berupa objek")
        with self._lock():
            batch = self.load()
            job = self._find(batch, job_id)
            if job["status"] == "qc_passed":
                return dict(job)
            if job["status"] != "processing":
                raise QueueError("hanya job processing yang dapat diselesaikan")
            now = _now()
            job.update(status="qc_passed", result=result, finished_at=now, updated_at=now)
            self._write_unlocked(batch)
            return dict(job)

    def fail(self, job_id: str, error: str) -> dict[str, Any]:
        """Kegagalan sementara masuk retry_pending; kegagalan setelah batas menjadi failed."""
        with self._lock():
            batch = self.load()
            job = self._find(batch, job_id)
            if job["status"] != "processing":
                raise QueueError("hanya job processing yang dapat ditandai gagal")
            now = _now()
            retry = job["attempts"] <= job["max_retries"]
            job.update(
                status="retry_pending" if retry else "failed",
                last_error=str(error or "kesalahan tidak diketahui")[:1000],
                updated_at=now,
            )
            if not retry:
                job["finished_at"] = now
            self._write_unlocked(batch)
            return dict(job)

    def recover_stale(self, *, max_age_seconds: int = 3600) -> list[str]:
        """Kembalikan job processing yang lease-nya kedaluwarsa ke retry/failed."""
        if type(max_age_seconds) is not int or max_age_seconds < 1:
            raise QueueError("max_age_seconds harus bilangan bulat positif")
        now_dt = datetime.now(timezone.utc)
        recovered = []
        with self._lock():
            batch = self.load()
            for job in batch["jobs"]:
                if job["status"] != "processing":
                    continue
                stamp = job.get("attempt_started_at")
                if not stamp:
                    continue
                try:
                    started = datetime.fromisoformat(stamp)
                    if started.tzinfo is None:
                        started = started.replace(tzinfo=timezone.utc)
                except (TypeError, ValueError):
                    raise QueueError(f"attempt_started_at tidak valid untuk {job['job_id']}")
                if (now_dt - started).total_seconds() < max_age_seconds:
                    continue
                retry = job["attempts"] <= job["max_retries"]
                job.update(
                    status="retry_pending" if retry else "failed",
                    last_error="lease kedaluwarsa; worker sebelumnya tidak menyelesaikan job",
                    updated_at=_now(),
                )
                if not retry:
                    job["finished_at"] = _now()
                recovered.append(job["job_id"])
            if recovered:
                self._write_unlocked(batch)
        return recovered

    @staticmethod
    def _find(batch: dict[str, Any], job_id: str) -> dict[str, Any]:
        for job in batch["jobs"]:
            if job["job_id"] == job_id:
                return job
        raise QueueError(f"job tidak ditemukan: {job_id}")
