"""Audit read-only untuk menemukan JSON pendamping yang belum ada di Disetujui."""
import hashlib
import json
import re
import tempfile
from pathlib import Path

from pipeline.drive import DriveAppsScript

TARGETS = {
    "20261129-442f1572",
    "20261129-980d31b2",
}
SHA256 = re.compile(r"^[a-f0-9]{64}$")
MAX_MANIFEST_BYTES = 1024 * 1024
MAX_VIDEO_BYTES = 512 * 1024 * 1024


def _hash_file(path):
    sha = hashlib.sha256()
    md5 = hashlib.md5(usedforsecurity=False)
    with Path(path).open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            sha.update(chunk)
            md5.update(chunk)
    return sha.hexdigest(), md5.hexdigest()


def audit_missing_manifests(approved_files, waiting_files, drive, targets=TARGETS):
    approved = {item.get("name"): item for item in approved_files}
    waiting_by_name = {}
    for item in waiting_files:
        waiting_by_name.setdefault(item.get("name"), []).append(item)

    results = []
    for content_id in sorted(targets):
        video = approved.get(content_id + ".mp4")
        candidates = waiting_by_name.get(content_id + ".json", [])
        record = {
            "content_id": content_id,
            "video_found_in_approved": bool(video),
            "manifest_candidates_in_waiting": len(candidates),
            "status": "perlu_tinjauan",
            "checks": [],
        }
        if not video:
            record["checks"].append("video_tidak_ditemukan_di_disetujui")
            results.append(record)
            continue
        if len(candidates) == 0:
            record["status"] = "json_tidak_ditemukan_di_menunggu_review"
            record["checks"].append("json_tidak_ditemukan_di_menunggu_review")
            results.append(record)
            continue
        if len(candidates) > 1:
            record["checks"].append("duplikat_json_di_menunggu_review")
            results.append(record)
            continue

        manifest_meta = candidates[0]
        record["manifest_candidate"] = {
            "id": manifest_meta.get("id"),
            "name": manifest_meta.get("name"),
            "mime_type": manifest_meta.get("mime_type"),
            "size": manifest_meta.get("size"),
            "md5": manifest_meta.get("md5"),
        }
        try:
            if video.get("mime_type") != "video/mp4":
                raise ValueError("mime_type_mp4_tidak_valid")
            if manifest_meta.get("mime_type") != "application/json":
                raise ValueError("mime_type_json_tidak_valid")
            video_size = int(video.get("size") or 0)
            manifest_size = int(manifest_meta.get("size") or 0)
            if video_size <= 0 or video_size > MAX_VIDEO_BYTES:
                raise ValueError("ukuran_mp4_di_luar_batas")
            if manifest_size <= 0 or manifest_size > MAX_MANIFEST_BYTES:
                raise ValueError("ukuran_json_tidak_diizinkan")

            with tempfile.TemporaryDirectory(prefix="kvp-manifest-audit-") as tmp:
                manifest_path = Path(tmp) / "candidate.json"
                drive.unduh(manifest_meta["id"], manifest_path)
                raw = manifest_path.read_bytes()
                if len(raw) != manifest_size:
                    raise ValueError("ukuran_json_tidak_cocok")
                manifest = json.loads(raw.decode("utf-8-sig"))
                video_ref = manifest.get("video") or {}
                declared_sha = str(video_ref.get("sha256") or "").lower()
                checks = {
                    "id_cocok": manifest.get("id") == content_id,
                    "stage_ceo": manifest.get("stage") == "ceo",
                    "status_waiting": manifest.get("status") == "waiting",
                    "video_file_id_cocok": video_ref.get("file_id") == video.get("id"),
                    "sha256_valid": bool(SHA256.fullmatch(declared_sha)),
                }
                record["checks"].extend(name for name, ok in checks.items() if ok)
                if not all(checks.values()):
                    record["status"] = "json_ditemukan_tetapi_metadata_tidak_cocok"
                    results.append(record)
                    continue

                video_path = Path(tmp) / "source.mp4"
                drive.unduh(video["id"], video_path)
                if video_path.stat().st_size != video_size:
                    raise ValueError("ukuran_mp4_aktual_tidak_cocok")
                actual_sha, actual_md5 = _hash_file(video_path)
                sha_ok = actual_sha == declared_sha
                md5_drive = str(video.get("md5") or "").lower()
                md5_manifest = str(video_ref.get("md5") or "").lower()
                md5_ok = (not md5_drive or actual_md5 == md5_drive) and (
                    not md5_manifest or actual_md5 == md5_manifest
                )
                record["sha256_declared"] = declared_sha
                record["sha256_recomputed"] = actual_sha
                record["md5_recomputed"] = actual_md5
                record["checks"].append("sha256_aktual_cocok" if sha_ok else "sha256_aktual_tidak_cocok")
                record["checks"].append("md5_aktual_cocok" if md5_ok else "md5_aktual_tidak_cocok")
                if sha_ok and md5_ok:
                    record["status"] = "pasangan_asli_ditemukan_dan_checksum_valid"
                else:
                    record["status"] = "checksum_tidak_cocok"
        except Exception as exc:
            record["checks"].append("audit_gagal:" + type(exc).__name__)
            record["status"] = "audit_gagal"
        results.append(record)

    return {
        "mode": "read_only",
        "source_folder": "Menunggu-Review",
        "approved_folder": "Disetujui",
        "targets_total": len(results),
        "results": results,
        "note": "Audit hanya mencari JSON asli di Menunggu-Review dan mencocokkannya dengan MP4 di Disetujui. Tidak membuat, memindahkan, mengubah, atau menghapus file Drive.",
    }


def main():
    config = json.loads(Path("config/drive.json").read_text(encoding="utf-8"))
    if not config.get("menunggu") or not config.get("disetujui"):
        raise SystemExit("Konfigurasi folder Menunggu-Review/Disetujui tidak lengkap")
    drive = DriveAppsScript()
    drive.health()
    approved_files = drive.list_folder(config["disetujui"])
    waiting_files = drive.list_waiting_folder(config["menunggu"])
    report = audit_missing_manifests(approved_files, waiting_files, drive)
    output = Path("artifacts/drive-missing-manifest-audit.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("DRIVE_MISSING_MANIFEST_AUDIT_OK")
    for item in report["results"]:
        print(f"- {item['content_id']}: {item['status']}")
    print("Read-only selesai; tidak ada perubahan Drive dan tidak ada upload YouTube.")


if __name__ == "__main__":
    main()
