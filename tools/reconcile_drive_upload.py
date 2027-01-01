"""Read-only staging Drive upload reconciliation report."""
import argparse
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path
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
        content_verification = []
        if result.get("status") == "verified_completed_pending":
            expected = result.get("reservation") or {}
            for item in result.get("matching_files", []):
                with tempfile.TemporaryDirectory(prefix="kvp-drive-reconcile-") as tmp:
                    target = Path(tmp) / "drive-artifact.bin"
                    bridge.unduh(item["id"], target)
                    sha256 = hashlib.sha256()
                    md5 = hashlib.md5(usedforsecurity=False)
                    with target.open("rb") as source:
                        for chunk in iter(lambda: source.read(1024 * 1024), b""):
                            sha256.update(chunk)
                            md5.update(chunk)
                    actual_sha256 = sha256.hexdigest()
                    actual_md5 = md5.hexdigest()
                    content_verification.append({
                        "file_id": item["id"],
                        "actual_sha256": actual_sha256,
                        "actual_md5": actual_md5,
                        "sha256_matches_reservation": actual_sha256 == expected.get("sha256"),
                        "md5_matches_reservation": actual_md5 == expected.get("md5"),
                        "content_verified": actual_sha256 == expected.get("sha256") and actual_md5 == expected.get("md5"),
                    })
            if not all(item["content_verified"] for item in content_verification):
                result["status"] = "content_checksum_conflict"
    except DriveBridgeError as exc:
        print(json.dumps({"status": "inspection_error", "error": str(exc)}, ensure_ascii=False))
        return 2

    print(json.dumps({
        "observed_at": datetime.now(timezone.utc).isoformat(),
        "runtime_environment": "staging",
        "mode": "non_mutating_session_probe",
        "idempotency_key": args.idempotency_key,
        "bridge_result": result,
        "downloaded_content_verification": content_verification if result.get("status") in {"verified_completed_pending", "content_checksum_conflict"} else [],
        "mutation_performed": False,
        "reservation_cleanup_performed": False,
    }, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
