#!/usr/bin/env python3
"""Read-only Google Drive Bridge preflight. Never uploads or mutates Drive."""
import json
import sys

EXPECTED = ("menunggu", "disetujui", "ditolak")


def summarize_health(result):
    if not isinstance(result, dict) or result.get("status") != "ok":
        raise ValueError("Bridge health tidak mengembalikan status ok")
    if result.get("bridge") != "kantor-virtual-drive-v1":
        raise ValueError("Identitas Bridge tidak sesuai")
    folders = result.get("folders")
    if not isinstance(folders, dict):
        raise ValueError("Informasi folder tidak lengkap")
    summary = {}
    for key in EXPECTED:
        item = folders.get(key)
        if not isinstance(item, dict):
            raise ValueError(f"Informasi folder {key} tidak tersedia")
        if item.get("mimeType") != "application/vnd.google-apps.folder":
            raise ValueError(f"Tujuan {key} bukan folder Google Drive")
        if not isinstance(item.get("name"), str) or not item["name"].strip():
            raise ValueError(f"Nama folder {key} tidak valid")
        summary[key] = {
            "name": item["name"],
            "can_add_children": item.get("canAddChildren") is True,
        }
    if summary["menunggu"]["can_add_children"] is not True:
        raise ValueError("Menunggu-Review tidak memiliki izin menambahkan file")
    return {
        "result": "PASS",
        "mode": "read-only",
        "bridge": "kantor-virtual-drive-v1",
        "folders": summary,
        "upload_performed": False,
        "drive_state_changed": False,
    }


def main():
    try:
        # Lazy import keeps contract tests dependency-free; requests is needed only
        # when the real network preflight is invoked.
        from pipeline.drive import DriveBridgeError, buat_drive_dari_env
        drive = buat_drive_dari_env()
        result = summarize_health(drive.health())
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (DriveBridgeError, ValueError) as exc:
        # Deliberately omit endpoint, credentials, IDs, and raw response bodies.
        print(json.dumps({
            "result": "BLOCKED",
            "mode": "read-only",
            "reason": str(exc),
            "upload_performed": False,
            "drive_state_changed": False,
        }, ensure_ascii=False, indent=2), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
