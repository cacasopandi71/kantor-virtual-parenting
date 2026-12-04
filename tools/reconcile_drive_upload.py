"""Read-only staging Drive upload reconciliation report."""
import argparse
import json
import os
import sys
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from pipeline.drive import DriveAppsScript, DriveBridgeError


def main():
    parser = argparse.ArgumentParser(description="Inspect one staging Drive upload reservation (read-only).")
    parser.add_argument("--idempotency-key", required=True, help="64-character SHA-256 idempotency key")
    args = parser.parse_args()

    if os.environ.get("KVP_RUNTIME_ENV") != "staging":
        parser.error("KVP_RUNTIME_ENV harus bernilai staging")
    if os.environ.get("KVP_ENABLE_STAGING_DRIVE_RECONCILIATION") != "true":
        parser.error("KVP_ENABLE_STAGING_DRIVE_RECONCILIATION=true wajib diaktifkan")
    url = os.environ.get("KVP_STAGING_DRIVE_BRIDGE_URL", "").strip()
    secret = os.environ.get("KVP_STAGING_DRIVE_BRIDGE_SECRET", "")
    if not url or not secret:
        parser.error("KVP_STAGING_DRIVE_BRIDGE_URL dan KVP_STAGING_DRIVE_BRIDGE_SECRET wajib tersedia")

    try:
        bridge = DriveAppsScript(url=url, secret=secret)
        result = bridge.inspect_upload(args.idempotency_key)
    except DriveBridgeError as exc:
        print(json.dumps({"status": "inspection_error", "error": str(exc)}, ensure_ascii=False))
        return 2

    print(json.dumps({
        "observed_at": datetime.now(timezone.utc).isoformat(),
        "runtime_environment": "staging",
        "mode": "read_only",
        "idempotency_key": args.idempotency_key,
        "bridge_result": result,
        "mutation_performed": False,
        "reservation_cleanup_performed": False,
    }, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
