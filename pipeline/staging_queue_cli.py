"""Explicit queue-intake CLI for the Neon staging branch.

Input JSON: {"batch_id":"optional-id","max_jobs":3,"jobs":[{"job_id":"optional","topic":"...","pillar":"...","age":"2-5 tahun"}]}
Run with: python -m pipeline.staging_queue_cli --file batch.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Callable

from .staging_queue_runtime import build_staging_queue_repository


def main(
    argv: list[str] | None = None,
    *,
    repository_factory: Callable[[], Any] | None = None,
) -> int:
    parser = argparse.ArgumentParser(description="Masukkan batch produksi ke Neon staging")
    parser.add_argument("--file", required=True, help="File JSON berisi batch dan daftar jobs")
    args = parser.parse_args(argv)
    try:
        payload = json.loads(Path(args.file).read_text(encoding="utf-8"))
        if not isinstance(payload, dict) or not isinstance(payload.get("jobs"), list):
            raise ValueError("Format batch JSON harus berupa objek dengan jobs berupa daftar")
        batch_id = payload.get("batch_id")
        max_jobs = payload.get("max_jobs", 3)
        if batch_id is not None and (not isinstance(batch_id, str) or not batch_id.strip()):
            raise ValueError("batch_id tidak valid")
        if type(max_jobs) is not int:
            raise ValueError("max_jobs harus bilangan bulat")
        repository = (repository_factory or build_staging_queue_repository)()
        result = repository.create_batch(payload["jobs"], batch_id=batch_id, max_jobs=max_jobs)
    except Exception as exc:
        print(f"Queue intake staging gagal: {type(exc).__name__}", file=sys.stderr)
        return 1

    print(json.dumps({
        "batch_id": result["batch_id"],
        "jobs": [{"job_id": job["job_id"], "status": job["status"]} for job in result["jobs"]],
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
