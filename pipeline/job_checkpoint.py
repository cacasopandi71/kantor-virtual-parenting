"""Atomic, content-verified local checkpoints for one render job.

Checkpoint files are recovery hints, never authorization records. Every mutation
is lease-fenced and atomically replaced; cached outputs are reused only when
their current bytes match the recorded digest and size.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any


class JobCheckpointError(RuntimeError):
    pass


def file_identity(path: str | Path) -> dict[str, Any]:
    target = Path(path)
    if not target.is_file() or target.stat().st_size <= 0:
        raise JobCheckpointError("File checkpoint tidak ada atau kosong")
    digest = hashlib.sha256()
    size = 0
    with target.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
            size += len(chunk)
    return {"path": str(target.resolve()), "sha256": digest.hexdigest(), "size": size}


class JobCheckpoint:
    VERSION = 1

    def __init__(self, path: str | Path, *, job_id: str, fingerprint: str, guard: Any):
        if not isinstance(job_id, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", job_id):
            raise JobCheckpointError("job_id checkpoint tidak valid")
        if not isinstance(fingerprint, str) or not re.fullmatch(r"[a-f0-9]{64}", fingerprint):
            raise JobCheckpointError("fingerprint checkpoint harus SHA-256")
        self.path = Path(path)
        self.job_id = job_id
        self.fingerprint = fingerprint
        self.guard = guard
        self.data: dict[str, Any] = {
            "version": self.VERSION, "job_id": job_id,
            "fingerprint": fingerprint, "scenes": {}, "stages": {},
        }
        if self.path.exists():
            self._load()

    def _load(self) -> None:
        try:
            loaded = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise JobCheckpointError("Checkpoint rusak; pemulihan otomatis ditolak") from exc
        if (not isinstance(loaded, dict) or loaded.get("version") != self.VERSION
                or loaded.get("job_id") != self.job_id
                or loaded.get("fingerprint") != self.fingerprint
                or not isinstance(loaded.get("scenes"), dict)
                or not isinstance(loaded.get("stages", {}), dict)):
            raise JobCheckpointError("Checkpoint tidak cocok dengan job/fingerprint saat ini")
        loaded.setdefault("stages", {})
        self.data = loaded

    def get_stage(self, name: str) -> Any:
        value = self.data["stages"].get(name)
        return value

    def set_stage(self, name: str, value: Any) -> None:
        if not isinstance(name, str) or not name.strip():
            raise JobCheckpointError("Nama stage checkpoint tidak valid")
        self.guard.assert_active()
        self.data["stages"][name] = value
        self.save()

    def save(self) -> None:
        self.guard.assert_active()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(prefix=f".{self.path.name}.", suffix=".tmp", dir=self.path.parent)
        temp = Path(temp_name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(self.data, stream, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
                stream.flush()
                os.fsync(stream.fileno())
            self.guard.assert_active()
            os.replace(temp, self.path)
        finally:
            temp.unlink(missing_ok=True)

    def scene(self, index: int) -> dict[str, Any]:
        value = self.data["scenes"].get(str(index), {})
        return dict(value) if isinstance(value, dict) else {}

    def update_scene(self, index: int, **values: Any) -> None:
        self.guard.assert_active()
        current = self.scene(index)
        current.update(values)
        self.data["scenes"][str(index)] = current
        self.save()

    @staticmethod
    def valid_file(record: Any) -> Path | None:
        if not isinstance(record, dict):
            return None
        path = record.get("path")
        digest = record.get("sha256")
        size = record.get("size")
        if (not isinstance(path, str) or not isinstance(digest, str)
                or not re.fullmatch(r"[a-f0-9]{64}", digest)
                or type(size) is not int or size <= 0):
            return None
        target = Path(path)
        try:
            actual = file_identity(target)
        except (OSError, JobCheckpointError):
            return None
        if actual["sha256"] != digest or actual["size"] != size:
            return None
        return target
