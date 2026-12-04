"""Drive review handoff processor for durable outbox events.

All external dependencies are injected. Importing this module never connects
to Neon or Google Drive. Drive writes are guarded by the outbox lease and use
the existing deterministic idempotency behavior in DriveAppsScript.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any


class DriveHandoffError(RuntimeError):
    """Invalid event, artifact, or incomplete Drive handoff."""


def _hashes(path: Path) -> tuple[str, str, int]:
    sha = hashlib.sha256()
    md5 = hashlib.md5(usedforsecurity=False)
    size = 0
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            sha.update(chunk)
            md5.update(chunk)
            size += len(chunk)
    return sha.hexdigest(), md5.hexdigest(), size


def _drive_url(file_id: str) -> str:
    return f"https://drive.google.com/file/d/{file_id}/view"


def build_drive_handoff_processor(
    artifact_store: Any,
    drive: Any,
    waiting_folder_id: str,
    *,
    work_root: str | Path | None = None,
):
    """Build a processor that uploads a verified video and review JSON.

    A retry uses identical filenames and bytes, allowing Drive Bridge to reuse
    completed uploads. The returned receipt is committed by the outbox worker
    only after both uploads have been confirmed.
    """
    if not isinstance(waiting_folder_id, str) or not waiting_folder_id.strip():
        raise ValueError("waiting_folder_id wajib berupa teks non-kosong")

    def process(event: dict[str, Any], guard: Any) -> dict[str, Any]:
        if not isinstance(event, dict) or event.get("event_type") != "drive_review_handoff":
            raise DriveHandoffError("Jenis event bukan drive_review_handoff")
        payload = event.get("payload")
        if not isinstance(payload, dict):
            raise DriveHandoffError("Payload outbox tidak valid")
        if payload.get("qc_passed") is not True:
            raise DriveHandoffError("Event tidak membawa penanda QC berhasil")
        manifest = payload.get("manifest")
        artifact_ref = payload.get("artifact_ref")
        if not isinstance(manifest, dict) or not isinstance(manifest.get("id"), str):
            raise DriveHandoffError("Manifest review tidak valid")
        job_id = manifest["id"]
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", job_id):
            raise DriveHandoffError("ID job tidak aman untuk nama berkas")
        if event.get("job_id") not in (None, job_id):
            raise DriveHandoffError("job_id event tidak cocok dengan manifest")
        if not isinstance(artifact_ref, dict):
            raise DriveHandoffError("artifact_ref wajib berupa objek")
        if payload.get("artifact_type") != "video":
            raise DriveHandoffError("Handoff hanya menerima artefak video")
        if artifact_ref.get("content_type") != "video/mp4":
            raise DriveHandoffError("Content type artefak harus video/mp4")
        if not all(isinstance(artifact_ref.get(key), str) for key in ("sha256", "md5")):
            raise DriveHandoffError("Checksum artefak tidak lengkap")
        if type(artifact_ref.get("size")) is not int or artifact_ref["size"] <= 0:
            raise DriveHandoffError("Ukuran artefak tidak valid")

        from .production import periksa_produksi

        problems = periksa_produksi(dict(manifest, stage="arsip"))
        if problems:
            raise DriveHandoffError("Produksi belum layak review: " + "; ".join(problems))

        guard.assert_active()
        with tempfile.TemporaryDirectory(dir=work_root) as directory:
            video_path = Path(directory) / f"{job_id}.mp4"
            artifact_store.get_file(artifact_ref, video_path)
            guard.assert_active()
            sha, md5, size = _hashes(video_path)
            if (sha != artifact_ref["sha256"] or md5 != artifact_ref["md5"]
                    or size != artifact_ref["size"]):
                raise DriveHandoffError("Checksum/ukuran video hasil unduhan tidak cocok")

            # Deterministic filename + content key makes this external write retry-safe.
            guard.assert_active()
            video_result = drive.unggah(
                video_path, waiting_folder_id, f"{job_id}.mp4",
                manifest.get("title", ""), guard=guard,
            )
            if not isinstance(video_result, dict) or not video_result.get("id"):
                raise DriveHandoffError("Drive tidak mengembalikan ID video")
            if video_result.get("md5") and video_result["md5"].lower() != md5:
                raise DriveHandoffError("Checksum MD5 video di Drive tidak cocok")

            handoff_timestamp = event.get("created_at") or manifest.get("updated_at")
            if not isinstance(handoff_timestamp, str) or not handoff_timestamp.strip():
                raise DriveHandoffError("Timestamp handoff yang stabil wajib tersedia")
            review_manifest = dict(
                manifest,
                stage="ceo",
                status="waiting",
                note="Menunggu persetujuan CEO",
                updated_at=handoff_timestamp,
                url=_drive_url(video_result["id"]),
                video={"file_id": video_result["id"], "sha256": sha, "md5": md5},
            )
            manifest_path = Path(directory) / f"{job_id}.json"
            with manifest_path.open("w", encoding="utf-8") as output:
                json.dump(review_manifest, output, ensure_ascii=False, indent=2,
                          allow_nan=False)
                output.write("\n")
                output.flush()
                os.fsync(output.fileno())

            # The second Drive mutation has its own lease assertion.
            guard.assert_active()
            manifest_result = drive.unggah(
                manifest_path, waiting_folder_id, f"{job_id}.json",
                f"Manifest produksi {job_id}", guard=guard,
            )
            if not isinstance(manifest_result, dict) or not manifest_result.get("id"):
                raise DriveHandoffError("Drive tidak mengembalikan ID manifest")

            return {
                "manifest_id": job_id,
                "video_file_id": video_result["id"],
                "manifest_file_id": manifest_result["id"],
                "video_url": _drive_url(video_result["id"]),
                "manifest_url": _drive_url(manifest_result["id"]),
                "sha256": sha,
                "md5": md5,
                "size": size,
                "video_reused": video_result.get("reused") is True,
                "manifest_reused": manifest_result.get("reused") is True,
            }

    return process
