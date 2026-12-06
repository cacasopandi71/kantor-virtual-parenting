"""Inventaris read-only folder Disetujui; tidak mengubah Drive atau memanggil YouTube."""
import hashlib
import json
import os
import re
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

# Running `python scripts/<file>.py` puts scripts/ (not the repository root)
# on sys.path. Add the project root so the pipeline package is importable in CI.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from pipeline.drive import DriveAppsScript, DriveBridgeError

MAX_MANIFEST_BYTES = 1024 * 1024
CONTENT_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,119}$")
SHA256 = re.compile(r"^[a-f0-9]{64}$")


def build_inventory(files, drive):
    grouped = defaultdict(dict)
    invalid = []
    for item in files:
        name = str(item.get("name", ""))
        path = Path(name)
        if path.suffix.lower() not in (".mp4", ".json"):
            invalid.append({"name": name, "reason": "ekstensi_tidak_dikenali"})
            continue
        content_id = path.stem
        if not CONTENT_ID.fullmatch(content_id):
            invalid.append({"name": name, "reason": "content_id_tidak_valid"})
            continue
        kind = path.suffix.lower()[1:]
        if kind in grouped[content_id]:
            invalid.append({"name": name, "reason": "duplikat_pasangan"})
        grouped[content_id][kind] = item

    records = []
    for content_id, pair in sorted(grouped.items()):
        video, companion = pair.get("mp4"), pair.get("json")
        record = {
            "content_id": content_id,
            "video": video,
            "manifest": companion,
            "pair_complete": bool(video and companion),
            "manifest_valid": False,
            "checks": [],
        }
        if not video or not companion:
            record["checks"].append("pasangan_mp4_json_tidak_lengkap")
            records.append(record)
            continue
        try:
            size = int(companion.get("size") or 0)
            if size <= 0 or size > MAX_MANIFEST_BYTES:
                raise ValueError("ukuran_json_tidak_diizinkan")
            with tempfile.TemporaryDirectory(prefix="kvp-drive-inventory-") as tmp:
                local = Path(tmp) / "manifest.json"
                drive.unduh(companion["id"], local)
                raw = local.read_bytes()
                if len(raw) != size:
                    raise ValueError("ukuran_json_tidak_cocok")
                manifest = json.loads(raw.decode("utf-8-sig"))
            video_meta = manifest.get("video") or {}
            valid_sha = isinstance(video_meta.get("sha256"), str) and bool(SHA256.fullmatch(video_meta["sha256"].lower()))
            checks = [
                manifest.get("id") == content_id,
                manifest.get("stage") == "ceo",
                manifest.get("status") in ("waiting", "approved"),
                video_meta.get("file_id") == video.get("id"),
                valid_sha,
                not video.get("md5") or not video_meta.get("md5") or video["md5"].lower() == str(video_meta["md5"]).lower(),
            ]
            labels = ["id_cocok", "stage_ceo", "status_review", "video_file_id_cocok", "sha256_tercatat", "md5_cocok"]
            record["checks"] = [label for label, ok in zip(labels, checks) if ok]
            record["manifest_valid"] = all(checks)
            record["manifest_status"] = manifest.get("status")
            record["sha256_declared"] = video_meta.get("sha256") if valid_sha else None
            record["sha256_recomputed"] = False
            if not record["manifest_valid"]:
                record["checks"].append("metadata_manifest_perlu_ditinjau")
        except Exception as exc:
            record["checks"].append("manifest_tidak_dapat_divalidasi:" + type(exc).__name__)
        records.append(record)
    return {
        "folder": "Disetujui",
        "files_total": len(files),
        "packages_total": len(records),
        "invalid_files": invalid,
        "packages": records,
        "note": "SHA-256 video hanya diperiksa keberadaan deklarasinya; isi MP4 tidak diunduh atau di-hash ulang pada inventaris read-only ini."
    }


def main():
    config = json.loads(Path("config/drive.json").read_text(encoding="utf-8"))
    folder_id = config.get("disetujui")
    if not folder_id:
        raise SystemExit("config/drive.json tidak memiliki ID folder Disetujui")
    drive = DriveAppsScript()
    drive.health()
    files = drive.list_folder(folder_id)
    report = build_inventory(files, drive)
    out = Path("artifacts/drive-approved-inventory.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("DRIVE_APPROVED_INVENTORY_OK")
    print(f"File: {report['files_total']}; paket: {report['packages_total']}; file tidak dikenali: {len(report['invalid_files'])}")
    for item in report["packages"]:
        status = "LENGKAP & METADATA VALID" if item["pair_complete"] and item["manifest_valid"] else "PERLU TINJAUAN"
        print(f"- {item['content_id']}: {status}")
    print("SHA-256 MP4 tidak dihitung ulang; tidak ada file Drive yang diubah.")


if __name__ == "__main__":
    main()
