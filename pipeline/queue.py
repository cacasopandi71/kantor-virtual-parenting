"""Antrean batch produksi lokal, persisten, dan berurutan.

QueueStore adalah penyimpanan lokal satu-host. Lock OS dilepas otomatis ketika
proses mati; ini BUKAN distributed lock atau durable storage lintas runner.
"""
from __future__ import annotations

import errno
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
COMPLETION_STATES = {"qc_passed", "waiting_ceo", "approved", "rejected"}


class QueueError(RuntimeError):
    """Kesalahan antrean dengan kode stabil untuk pemanggil."""

    def __init__(self, message: str, *, code: str = "QUEUE_ERROR"):
        self.code = code
        super().__init__(message)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _job_id() -> str:
    return uuid.uuid4().hex


def _parse_timestamp(value: Any, field: str) -> datetime:
    if not isinstance(value, str) or not value:
        raise QueueError(f"{field} wajib berupa timestamp ISO-8601")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise QueueError(f"{field} bukan timestamp ISO-8601 valid") from exc
    if parsed.tzinfo is None:
        raise QueueError(f"{field} wajib memiliki zona waktu")
    return parsed.astimezone(timezone.utc)


def create_batch(
    jobs: list[dict[str, Any]],
    *,
    batch_id: str | None = None,
    max_jobs: int = MAX_BATCH_JOBS,
) -> dict[str, Any]:
    """Buat batch maksimal tiga job dengan identitas dan status awal."""
    if not isinstance(jobs, list) or not jobs:
        raise QueueError("batch harus berisi minimal satu job")
    if type(max_jobs) is not int or not 1 <= max_jobs <= MAX_BATCH_JOBS:
        raise QueueError(f"max_jobs harus antara 1 dan {MAX_BATCH_JOBS}")
    if len(jobs) > max_jobs:
        raise QueueError(f"jumlah job melebihi batas batch ({max_jobs})")
    if batch_id is not None and (not isinstance(batch_id, str) or not batch_id.strip()):
        raise QueueError("batch_id tidak boleh kosong")

    created = _now()
    normalized = []
    seen: set[str] = set()
    for item in jobs:
        if not isinstance(item, dict):
            raise QueueError("setiap job harus berupa objek")
        topic = item.get("topic")
        pillar = item.get("pillar", "")
        age = item.get("age", "2-5 tahun")
        if not isinstance(topic, str) or not topic.strip():
            raise QueueError("topic wajib berupa teks dan tidak boleh kosong")
        if not isinstance(pillar, str):
            raise QueueError("pillar harus berupa teks")
        if not isinstance(age, str) or not age.strip():
            raise QueueError("age wajib berupa teks dan tidak boleh kosong")
        raw_id = item.get("job_id")
        job_id = _job_id() if raw_id is None else raw_id
        if not isinstance(job_id, str) or not job_id.strip() or job_id in seen:
            raise QueueError("job_id kosong, tidak valid, atau duplikat")
        seen.add(job_id)
        normalized.append({
            "job_id": job_id, "topic": topic.strip(), "pillar": pillar.strip(),
            "age": age.strip(), "status": "queued", "attempts": 0,
            "max_retries": 2, "created_at": created, "updated_at": created,
            "started_at": None, "attempt_started_at": None, "finished_at": None,
            "last_error": None, "result": None,
        })

    return {
        "schema_version": SCHEMA_VERSION, "revision": 0,
        "batch_id": (batch_id or _job_id()).strip(),
        "created_at": created, "updated_at": created,
        "max_jobs": max_jobs, "jobs": normalized,
    }


def validate_batch(batch: dict[str, Any]) -> None:
    if not isinstance(batch, dict) or batch.get("schema_version") != SCHEMA_VERSION:
        raise QueueError("schema antrean tidak didukung")
    if not isinstance(batch.get("batch_id"), str) or not batch["batch_id"].strip():
        raise QueueError("batch_id tidak valid")
    if type(batch.get("revision")) is not int or batch["revision"] < 0:
        raise QueueError("revision tidak valid")
    for field in ("created_at", "updated_at"):
        _parse_timestamp(batch.get(field), field)
    jobs, maximum = batch.get("jobs"), batch.get("max_jobs")
    if not isinstance(jobs, list) or not jobs:
        raise QueueError("batch tidak memiliki daftar jobs")
    if type(maximum) is not int or not 1 <= maximum <= MAX_BATCH_JOBS or len(jobs) > maximum:
        raise QueueError("max_jobs atau jumlah job tidak valid")

    ids: set[str] = set()
    for job in jobs:
        if not isinstance(job, dict) or job.get("status") not in STATES:
            raise QueueError("job atau status tidak valid")
        job_id = job.get("job_id")
        if not isinstance(job_id, str) or not job_id.strip() or job_id in ids:
            raise QueueError("job_id kosong atau duplikat")
        ids.add(job_id)
        if not isinstance(job.get("topic"), str) or not job["topic"].strip():
            raise QueueError(f"topic tidak valid untuk {job_id}")
        if not isinstance(job.get("pillar"), str) or not isinstance(job.get("age"), str) or not job["age"].strip():
            raise QueueError(f"pillar/age tidak valid untuk {job_id}")
        if type(job.get("attempts")) is not int or job["attempts"] < 0:
            raise QueueError(f"attempts tidak valid untuk {job_id}")
        if type(job.get("max_retries")) is not int or job["max_retries"] < 0:
            raise QueueError(f"max_retries tidak valid untuk {job_id}")
        for field in ("created_at", "updated_at"):
            _parse_timestamp(job.get(field), f"{job_id}.{field}")
        for field in ("started_at", "attempt_started_at", "finished_at"):
            if job.get(field) is not None:
                _parse_timestamp(job[field], f"{job_id}.{field}")
        if job["status"] == "processing" and not job.get("attempt_started_at"):
            raise QueueError(f"job processing tanpa attempt_started_at: {job_id}")
        if job.get("result") is not None and not isinstance(job["result"], dict):
            raise QueueError(f"result harus berupa objek untuk {job_id}")


class QueueStore:
    """JSON atomik dengan advisory lock OS; hanya aman untuk satu host/filesystem."""

    def __init__(self, path: str | Path, *, lock_timeout: float = 5.0):
        if lock_timeout < 0:
            raise QueueError("lock_timeout tidak boleh negatif")
        self.path = Path(path)
        self.lock_path = self.path.with_suffix(self.path.suffix + ".lock")
        self.lock_timeout = lock_timeout

    @contextmanager
    def _lock(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # File lock boleh tetap ada; kepemilikan ditentukan oleh kernel, bukan
        # keberadaan file. Kernel melepas lock otomatis ketika proses berhenti.
        fd = os.open(str(self.lock_path), os.O_CREAT | os.O_RDWR, 0o600)
        deadline = time.monotonic() + self.lock_timeout
        locked = False
        try:
            while not locked:
                try:
                    if os.name == "nt":
                        import msvcrt
                        os.lseek(fd, 0, os.SEEK_SET)
                        if os.fstat(fd).st_size == 0:
                            os.write(fd, b"0")
                            os.lseek(fd, 0, os.SEEK_SET)
                        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                    else:
                        import fcntl
                        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    locked = True
                except (OSError, BlockingIOError) as exc:
                    if time.monotonic() >= deadline:
                        raise QueueError("timeout menunggu lock antrean") from exc
                    time.sleep(0.05)
            yield
        finally:
            if locked:
                if os.name == "nt":
                    import msvcrt
                    os.lseek(fd, 0, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)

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
            current = self.load()
            if batch["revision"] != current["revision"]:
                raise QueueError("snapshot antrean kedaluwarsa; muat ulang sebelum menyimpan")
            self._write_unlocked(batch)

    def _write_unlocked(self, batch: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        batch["revision"] = batch.get("revision", 0) + 1
        batch["updated_at"] = _now()
        tmp = self.path.with_name(self.path.name + f".{uuid.uuid4().hex}.tmp")
        try:
            with tmp.open("w", encoding="utf-8") as stream:
                json.dump(batch, stream, ensure_ascii=False, indent=2)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(tmp, self.path)
            if os.name != "nt":
                dir_fd = os.open(str(self.path.parent), os.O_RDONLY)
                try:
                    os.fsync(dir_fd)
                finally:
                    os.close(dir_fd)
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
        with self._lock():
            batch = self.load()
            if any(j["status"] == "processing" for j in batch["jobs"]):
                return None
            job = next((j for j in batch["jobs"] if j["status"] in {"queued", "retry_pending"}), None)
            if job is None:
                return None
            now = _now()
            job.update(status="processing", attempts=job["attempts"] + 1,
                       started_at=job["started_at"] or now, attempt_started_at=now,
                       updated_at=now, last_error=None)
            self._write_unlocked(batch)
            return dict(job)

    def complete(self, job_id: str, result: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(result, dict):
            raise QueueError("result harus berupa objek")
        with self._lock():
            batch = self.load()
            job = self._find(batch, job_id)
            if job["status"] in COMPLETION_STATES:
                if job.get("result") == result:
                    return dict(job)
                raise QueueError("job sudah selesai dengan result berbeda")
            if job["status"] != "processing":
                raise QueueError("hanya job processing yang dapat diselesaikan")
            now = _now()
            job.update(status="qc_passed", result=result, finished_at=now, updated_at=now)
            self._write_unlocked(batch)
            return dict(job)

    def submit_for_ceo(self, job_id: str) -> dict[str, Any]:
        return self._transition(job_id, "qc_passed", "waiting_ceo")

    def decide_ceo(self, job_id: str, *, approved: bool) -> dict[str, Any]:
        if type(approved) is not bool:
            raise QueueError("approved harus boolean")
        return self._transition(job_id, "waiting_ceo", "approved" if approved else "rejected")

    def _transition(self, job_id: str, expected: str, target: str) -> dict[str, Any]:
        with self._lock():
            batch = self.load()
            job = self._find(batch, job_id)
            if job["status"] == target:
                return dict(job)
            if job["status"] != expected:
                raise QueueError(f"transisi {job['status']} ke {target} tidak diizinkan")
            job.update(status=target, updated_at=_now())
            self._write_unlocked(batch)
            return dict(job)

    def fail(self, job_id: str, error: str) -> dict[str, Any]:
        with self._lock():
            batch = self.load()
            job = self._find(batch, job_id)
            if job["status"] != "processing":
                raise QueueError("hanya job processing yang dapat ditandai gagal")
            now = _now()
            retry = job["attempts"] <= job["max_retries"]
            job.update(status="retry_pending" if retry else "failed",
                       last_error=str(error or "kesalahan tidak diketahui")[:1000],
                       updated_at=now)
            if not retry:
                job["finished_at"] = now
            self._write_unlocked(batch)
            return dict(job)

    def recover_stale(self, *, max_age_seconds: int = 3600) -> list[str]:
        if type(max_age_seconds) is not int or max_age_seconds < 1:
            raise QueueError("max_age_seconds harus bilangan bulat positif")
        now_dt = datetime.now(timezone.utc)
        recovered = []
        with self._lock():
            batch = self.load()
            for job in batch["jobs"]:
                if job["status"] != "processing":
                    continue
                started = _parse_timestamp(job.get("attempt_started_at"),
                                           f"{job['job_id']}.attempt_started_at")
                age = (now_dt - started).total_seconds()
                if age < 0:
                    raise QueueError(f"lease memiliki timestamp masa depan: {job['job_id']}")
                if age < max_age_seconds:
                    continue
                retry = job["attempts"] <= job["max_retries"]
                now = _now()
                job.update(status="retry_pending" if retry else "failed",
                           last_error="lease kedaluwarsa; worker sebelumnya tidak menyelesaikan job",
                           updated_at=now)
                if not retry:
                    job["finished_at"] = now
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
