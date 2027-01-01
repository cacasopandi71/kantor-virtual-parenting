"""Inventaris read-only folder Disetujui dengan verifikasi checksum MP4 aktual."""
import hashlib
import json
import re
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from pipeline.drive import DriveAppsScript

MAX_MANIFEST_BYTES = 1024 * 1024
MAX_VIDEO_BYTES = 512 * 1024 * 1024
CONTENT_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,119}$")
SHA256 = re.compile(r"^[a-f0-9]{64}$")


def _hash_file(path):
    sha = hashlib.sha256()
    md5 = hashlib.md5(usedforsecurity=False)
    with Path(path).open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            sha.update(chunk)
            md5.update(chunk)
    return sha.hexdigest(), md5.hexdigest()


def build_inventory(files, drive):
    grouped = defaultdict(dict)
    duplicate_ids = set()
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
            duplicate_ids.add(content_id)
            invalid.append({"name": name, "reason": "duplikat_pasangan", "content_id": content_id})
            continue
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
            "video_checksum_valid": False,
            "checks": [],
        }
        if content_id in duplicate_ids:
            record["checks"].append("duplikat_content_id_perlu_ditinjau")
            records.append(record)
            continue
        if not video or not companion:
            record["checks"].append("pasangan_mp4_json_tidak_lengkap")
            records.append(record)
            continue
        try:
            if video.get("mime_type") != "video/mp4":
                raise ValueError("mime_type_mp4_tidak_valid")
            if companion.get("mime_type") != "application/json":
                raise ValueError("mime_type_json_tidak_valid")
            video_size = int(video.get("size") or 0)
            json_size = int(companion.get("size") or 0)
            if video_size <= 0 or video_size > MAX_VIDEO_BYTES:
                raise ValueError("ukuran_mp4_di_luar_batas")
            if json_size <= 0 or json_size > MAX_MANIFEST_BYTES:
                raise ValueError("ukuran_json_tidak_diizinkan")

            with tempfile.TemporaryDirectory(prefix="kvp-drive-inventory-") as tmp:
                manifest_path = Path(tmp) / "manifest.json"
                drive.unduh(companion["id"], manifest_path)
                raw = manifest_path.read_bytes()
                if len(raw) != json_size:
                    raise ValueError("ukuran_json_tidak_cocok")
                manifest = json.loads(raw.decode("utf-8-sig"))

                video_meta = manifest.get("video") or {}
                declared_sha = video_meta.get("sha256")
                valid_sha = isinstance(declared_sha, str) and bool(SHA256.fullmatch(declared_sha.lower()))
                md5_meta = str(video_meta.get("md5") or "").lower()
                md5_drive = str(video.get("md5") or "").lower()
                checks = [
                    manifest.get("id") == content_id,
                    manifest.get("stage") == "ceo",
                    manifest.get("status") in ("waiting", "approved"),
                    video_meta.get("file_id") == video.get("id"),
                    valid_sha,
                    not md5_drive or not md5_meta or md5_drive == md5_meta,
                ]
                labels = ["id_cocok", "stage_ceo", "status_review", "video_file_id_cocok", "sha256_tercatat", "md5_metadata_cocok"]
                record["checks"] = [label for label, ok in zip(labels, checks) if ok]
                record["manifest_valid"] = all(checks)
                record["manifest_status"] = manifest.get("status")
                record["sha256_declared"] = declared_sha if valid_sha else None

                if record["manifest_valid"]:
                    video_path = Path(tmp) / "video.mp4"
                    drive.unduh(video["id"], video_path)
                    if video_path.stat().st_size != video_size:
                        raise ValueError("ukuran_mp4_aktual_tidak_cocok")
                    actual_sha, actual_md5 = _hash_file(video_path)
                    record["sha256_recomputed"] = actual_sha
                    record["md5_recomputed"] = actual_md5
                    sha_ok = actual_sha == declared_sha.lower()
                    md5_ok = not md5_drive or actual_md5 == md5_drive
                    md5_manifest_ok = not md5_meta or actual_md5 == md5_meta
                    record["video_checksum_valid"] = sha_ok and md5_ok and md5_manifest_ok
                    if sha_ok:
                        record["checks"].append("sha256_aktual_cocok")
                    else:
                        record["checks"].append("sha256_aktual_tidak_cocok")
                    if md5_ok and md5_manifest_ok:
                        record["checks"].append("md5_aktual_cocok")
                    else:
                        record["checks"].append("md5_aktual_tidak_cocok")
                else:
                    record["sha256_recomputed"] = False
                    record["checks"].append("metadata_manifest_perlu_ditinjau")
        except Exception as exc:
            record["checks"].append("validasi_gagal:" + type(exc).__name__)
        records.append(record)

    return {
        "folder": "Disetujui",
        "files_total": len(files),
        "packages_total": len(records),
        "invalid_files": invalid,
        "packages": records,
        "note": "MP4 diunduh sementara ke runner untuk menghitung ulang SHA-256 dan MD5; file Drive tidak diubah. Maksimum ukuran MP4 per paket 512 MiB."
    }


def main():
    config = json.loads(Path("config/drive.json").read_text(encoding="utf-8"))
    folder_id = config.get("disetujui")
    if not folder_id:
        raise SystemExit("config/drive.json tidak memiliki ID folder Disetujui")
    drive = DriveAppsScript()
    drive.health()
    report = build_inventory(drive.list_folder(folder_id), drive)
    out = Path("artifacts/drive-approved-inventory.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("DRIVE_APPROVED_INVENTORY_OK")
    print(f"File: {report['files_total']}; paket: {report['packages_total']}; file tidak dikenali: {len(report['invalid_files'])}")
    for item in report["packages"]:
        ready = item["pair_complete"] and item["manifest_valid"] and item["video_checksum_valid"]
        print(f"- {item['content_id']}: {'CHECKSUM VALID' if ready else 'PERLU TINJAUAN'}")
    print("Read-only selesai; tidak ada perubahan Drive dan tidak ada upload YouTube.")


if __name__ == "__main__":
    main()
