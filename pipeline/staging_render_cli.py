"""CLI entry point for one explicitly opted-in Neon staging render job.

Run with: python -m pipeline.staging_render_cli --batch-id <batch-id>
This command is inert until invoked and staging runtime flags are validated.
"""
from __future__ import annotations

import argparse
import json
import sys
from typing import Any, Callable

from .staging_render_runtime import run_staging_render_once


def main(argv: list[str] | None = None, *, runner: Callable[..., Any] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Jalankan satu job render/QC pada Neon staging")
    parser.add_argument("--batch-id", required=True, help="ID batch yang sudah ada pada Neon staging")
    args = parser.parse_args(argv)
    execute = runner or run_staging_render_once
    try:
        result = execute(args.batch_id)
    except Exception as exc:
        # Do not print arbitrary provider/database exception messages that may
        # contain request details or credentials.
        print(f"Worker staging gagal: {type(exc).__name__}", file=sys.stderr)
        return 1

    if result is None:
        print(json.dumps({"status": "idle", "batch_id": args.batch_id}, ensure_ascii=False))
        return 0
    print(json.dumps({
        "status": result.get("status", "processed"),
        "job_id": result.get("job_id"),
        "batch_id": args.batch_id,
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
