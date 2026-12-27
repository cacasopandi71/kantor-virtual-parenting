"""Orkestrator online v8: riset -> skrip & penjaga -> produksi -> QC -> Google Drive review.
Publisher YouTube tetap terpisah dan hanya berjalan setelah rekonsiliasi approval.
"""
import argparse
import hashlib
import json
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .llm_router import Router
from .providers import bangun_rantai
from .manajer import id_job, judul_terbaru
from .peneliti import teliti
from .penjaga import jaga_skrip
from .produksi import produksi_video
from .qc import periksa_video
from .review import antar_ke_review, simpan_manifes
from .script_schema import CFG
from .sutradara import cari_klip, unduh
from .suara import edge_tts_sintesis, google_cloud_tts_sintesis
from .public_activity import kirim_aktivitas

WIB = timezone(timedelta(hours=7))
ROOT = Path(__file__).resolve().parent.parent


def _wib():
    return datetime.now(WIB).isoformat(timespec="seconds")


def _json_file(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))




def _activity(stage, state):
    """Suppress external office telemetry for isolated artifact-only production."""
    if os.environ.get("ALBIRUNI_ARTIFACT_ONLY") == "1":
        return
    kirim_aktivitas(stage, state)


def _run_with_activity(stages, fn, *args, **kwargs):
    """Emit one lifecycle state to each role participating in a synchronous stage."""
    if isinstance(stages, str):
        stages = (stages,)
    else:
        stages = tuple(stages)
    for stage in stages:
        _activity(stage, "working")
    try:
        result = fn(*args, **kwargs)
    except Exception:
        for stage in stages:
            _activity(stage, "error")
        raise
    for stage in stages:
        _activity(stage, "idle")
    return result


def _serahkan_ke_drive(manifes, video_path, drive_cfg, manifests_dir, now):
    """Serahkan artefak QC ke Drive; dipisahkan agar dapat dijadikan tahap resumable."""
    from .drive import buat_drive_dari_env

    drive = buat_drive_dari_env()
    final = antar_ke_review(manifes, video_path, drive, drive_cfg["menunggu"], now)
    _activity("arsip", "idle")
    _activity("ceo", "waiting")
    simpan_manifes(manifests_dir / f"{manifes['id']}.json", final)
    return final


def _validasi_job_id(job_id):
    if not isinstance(job_id, str) or not job_id.strip():
        raise ValueError("job_id harus berupa teks yang tidak kosong")
    normalized = job_id.strip()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", normalized):
        raise ValueError("job_id hanya boleh berisi huruf, angka, titik, garis bawah, dan tanda hubung")
    return normalized


def _sidik_permintaan(topik, pilar, usia, konteks=None):
    payload = json.dumps(
        {"topik": topik, "pilar": pilar, "usia": usia, "konteks": konteks or {}},
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _sha256_path(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _simpan_checkpoint(path, checkpoint):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    try:
        with temporary.open("w", encoding="utf-8") as stream:
            json.dump(checkpoint, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def _muat_checkpoint_qc(path, job_id, fingerprint, workdir):
    path = Path(path)
    if not path.is_file():
        return None
    try:
        checkpoint = _json_file(path)
    except (OSError, ValueError) as exc:
        raise RuntimeError("Checkpoint QC tidak dapat dibaca; hentikan retry otomatis") from exc
    if checkpoint.get("schema_version") != 1 or checkpoint.get("job_id") != job_id:
        raise RuntimeError("Checkpoint QC tidak cocok dengan job_id atau versinya")
    if checkpoint.get("request_fingerprint") != fingerprint:
        raise RuntimeError("job_id sudah terikat pada input berbeda; gunakan job_id baru")
    state = checkpoint.get("state")
    if state not in ("qc_passed", "drive_handoff_started", "drive_handoff_completed"):
        raise RuntimeError("Status checkpoint QC tidak dikenal; retry otomatis dihentikan")
    artifact = checkpoint.get("video_path")
    if not isinstance(artifact, str) or not artifact:
        raise RuntimeError("Checkpoint QC tidak memiliki referensi video")
    workdir = Path(workdir).resolve()
    video_path = Path(artifact).resolve()
    try:
        video_path.relative_to(workdir)
    except ValueError:
        raise RuntimeError("Referensi video checkpoint berada di luar workdir") from None
    if not video_path.is_file() or _sha256_path(video_path) != checkpoint.get("video_sha256"):
        raise RuntimeError("Artefak video checkpoint hilang atau checksum berubah")
    manifest = checkpoint.get("manifest")
    if not isinstance(manifest, dict) or manifest.get("id") != job_id:
        raise RuntimeError("Manifest checkpoint tidak valid")
    subtitle = video_path.parent / "sub.ass"
    if not subtitle.is_file() or subtitle.stat().st_size == 0:
        raise RuntimeError("Subtitle checkpoint hilang atau kosong")
    return checkpoint


def _jalankan(topik="", pilar="", usia="2-5 tahun", sumber_path="config/sumber.json",
             musik_path="musik/licenses.json", drive_cfg_path="config/drive.json",
             manifests_dir="state/manifests", work_root=".kerja", font="DejaVu Sans",
             job_id=None, artifact_only=False):
    sumber = _json_file(sumber_path)
    lisensi = _json_file(musik_path)
    drive_cfg = {} if artifact_only else _json_file(drive_cfg_path)
    if not artifact_only:
        for key in ("menunggu", "disetujui", "ditolak", "pemilik"):
            if not isinstance(drive_cfg.get(key), str) or not drive_cfg[key].strip() or "GANTI" in drive_cfg[key].upper():
                raise RuntimeError(f"config/drive.json: {key} belum dikonfigurasi")
        if not os.environ.get("DRIVE_BRIDGE_URL") or not os.environ.get("DRIVE_BRIDGE_SECRET"):
            raise RuntimeError("GitHub Variables/Secrets DRIVE_BRIDGE_URL dan DRIVE_BRIDGE_SECRET belum diatur")
    manifests_dir = Path(manifests_dir)
    manifests_dir.mkdir(parents=True, exist_ok=True)
    job_id = id_job() if job_id is None else _validasi_job_id(job_id)
    workdir = Path(work_root) / job_id
    checkpoint_path = workdir / "qc-checkpoint.json"
    fingerprint = _sidik_permintaan(
        topik, pilar, usia,
        {"sumber": sumber, "lisensi": lisensi, "drive_cfg": drive_cfg,
         "music_id": os.environ.get("MUSIC_ID", ""), "font": font,
         "artifact_only": bool(artifact_only)},
    )
    checkpoint = _muat_checkpoint_qc(checkpoint_path, job_id, fingerprint, workdir)
    existing_manifest = manifests_dir / f"{job_id}.json"
    if checkpoint is None and existing_manifest.exists():
        raise RuntimeError(
            f"Manifest untuk job_id {job_id} sudah ada; menolak menimpa artefak lama"
        )
    if checkpoint is not None:
        final_manifest = existing_manifest
        if final_manifest.is_file():
            saved = _json_file(final_manifest)
            saved_video = saved.get("video") or {}
            if (saved.get("id") == job_id and saved.get("status") == "waiting"
                    and saved.get("stage") == "ceo"
                    and saved_video.get("sha256") == checkpoint.get("video_sha256")):
                return {
                    "id": job_id, "title": saved.get("title", ""), "status": saved["status"],
                    "stage": saved["stage"], "drive_url": saved.get("url", ""),
                    "qc": checkpoint.get("qc", {}), "resume": "drive_handoff_already_saved"
                }
            raise RuntimeError("Manifest lokal sudah ada tetapi bukan hasil handoff final yang dapat diverifikasi")
        if checkpoint.get("state") not in ("qc_passed", "drive_handoff_started"):
            raise RuntimeError("Status checkpoint tidak mengizinkan handoff ulang")
        manifest_qc = checkpoint["manifest"]
        checkpoint["state"] = "drive_handoff_started"
        _simpan_checkpoint(checkpoint_path, checkpoint)
        final = _serahkan_ke_drive(
            manifest_qc, checkpoint["video_path"], drive_cfg, manifests_dir, manifest_qc["updated_at"]
        )
        checkpoint["state"] = "drive_handoff_completed"
        checkpoint["drive_file_id"] = (final.get("video") or {}).get("file_id")
        _simpan_checkpoint(checkpoint_path, checkpoint)
        checkpoint_path.unlink(missing_ok=True)
        return {
            "id": job_id, "title": final.get("title", ""), "status": final["status"],
            "stage": final["stage"], "drive_url": final.get("url", ""),
            "qc": checkpoint.get("qc", {}), "resume": "drive_handoff_completed"
        }
    if workdir.exists() and any(workdir.iterdir()):
        raise RuntimeError(
            f"Workdir {workdir} sudah berisi artefak tanpa checkpoint QC; "
            "menolak menimpa atau menganggapnya dapat dilanjutkan"
        )
    workdir.mkdir(parents=True, exist_ok=True)
    rantai = bangun_rantai()
    if not rantai:
        raise RuntimeError("Tidak ada LLM provider aktif; isi API key dan model di config/pipeline.json")
    cache = ROOT / ".cache" / "llm"
    router_penulis = Router(rantai, cache)
    router_penilai = Router(rantai[::-1] if len(rantai) > 1 else rantai, cache)
    terdahulu = []
    for p in manifests_dir.glob("*.json"):
        try:
            terdahulu.append(_json_file(p))
        except (OSError, ValueError):
            continue
    brief = _run_with_activity("peneliti", teliti, router_penulis, sumber, topik, pilar, usia, judul_terbaru(terdahulu))
    konteks_penulisan = (brief["topik"] + "\nSudut bahasan: " + brief["sudut_bahasan"] + "\nPoin dari sumber terkurasi: " + json.dumps(brief["poin_berdasar_sumber"], ensure_ascii=False) + "\nHindari: " + json.dumps(brief.get("hal_yang_harus_dihindari", []), ensure_ascii=False))
    hasil_jaga = _run_with_activity(("penulis", "penjaga"), jaga_skrip, router_penulis, router_penilai, job_id, konteks_penulisan, brief["pilar"], brief["usia"], sumber)
    skrip = hasil_jaga["skrip"]
    musik_id = os.environ.get("MUSIC_ID", "")
    if not musik_id or musik_id not in lisensi:
        raise RuntimeError("MUSIC_ID harus menunjuk entri yang ada di musik/licenses.json")
    rantai_tts = [
        ("edge_tts", edge_tts_sintesis),
        ("google_cloud_tts", google_cloud_tts_sintesis),
    ]
    hasil_video = produksi_video(skrip, workdir, musik_id, lisensi, cari_klip, unduh,
                                 rantai_tts, folder_musik="musik", font=font, on_stage=_activity)
    _activity("arsip", "working")
    try:
        qc = periksa_video(hasil_video["video_path"])
    except Exception:
        _activity("arsip", "error")
        raise
    subtitle = workdir / "sub.ass"
    if not subtitle.is_file() or subtitle.stat().st_size == 0:
        _activity("arsip", "error")
        raise RuntimeError("subtitle ASS tidak ditemukan atau kosong setelah render")
    qc["subtitle_ass"] = True
    production = dict(hasil_video["production"])
    production.update({"script_sha256": hasil_jaga["script_sha256"],
                       "llm_provider": hasil_jaga["penulis"],
                       "research_provider": brief["penyedia"],
                       "qa": hasil_jaga["qa"], "qc_teknis": qc,
                       "riset": {"sudut_bahasan": brief["sudut_bahasan"],
                                 "poin_berdasar_sumber": brief["poin_berdasar_sumber"],
                                 "hal_yang_harus_dihindari": brief.get("hal_yang_harus_dihindari", [])}})
    now = _wib()
    manifes = {"id": job_id, "title": skrip["judul"], "stage": "arsip", "status": "ok",
               "note": "Produksi dan QC lolos; menyiapkan paket review", "updated_at": now,
               "production": production, "script": skrip}
    if artifact_only:
        manifes["stage"] = "ceo"
        manifes["status"] = "waiting"
        manifes["note"] = "Produksi dan QC lolos; menunggu review CEO melalui GitHub Actions artifact."
        production["renderer"] = "FFmpeg"
        manifes["production"] = production
        simpan_manifes(manifests_dir / f"{job_id}.json", manifes)
        return {"id": job_id, "title": skrip["judul"], "status": "waiting",
                "stage": "ceo", "artifact_only": True, "qc": qc,
                "llm_penulis": hasil_jaga["penulis"],
                "llm_penilai": hasil_jaga["penilai"],
                "riset": brief["penyedia"], "tts": production["tts_provider"]}

    checkpoint = {
        "schema_version": 1,
        "state": "qc_passed",
        "job_id": job_id,
        "request_fingerprint": fingerprint,
        "video_path": str(Path(hasil_video["video_path"]).resolve()),
        "video_sha256": _sha256_path(hasil_video["video_path"]),
        "qc": qc,
        "manifest": manifes,
        "created_at": now,
    }
    _simpan_checkpoint(checkpoint_path, checkpoint)
    # Persist the handoff boundary before the first external Drive side effect.
    checkpoint["state"] = "drive_handoff_started"
    _simpan_checkpoint(checkpoint_path, checkpoint)
    try:
        final = _serahkan_ke_drive(
            manifes, hasil_video["video_path"], drive_cfg, manifests_dir, now
        )
    except Exception:
        _activity("arsip", "error")
        raise
    checkpoint["state"] = "drive_handoff_completed"
    checkpoint["drive_file_id"] = (final.get("video") or {}).get("file_id")
    _simpan_checkpoint(checkpoint_path, checkpoint)
    checkpoint_path.unlink(missing_ok=True)
    return {"id": job_id, "title": skrip["judul"], "status": final["status"],
            "stage": final["stage"], "drive_url": final["url"], "qc": qc,
            "llm_penulis": hasil_jaga["penulis"], "llm_penilai": hasil_jaga["penilai"],
            "riset": brief["penyedia"], "tts": production["tts_provider"]}



def jalankan(topik="", pilar="", usia="2-5 tahun", sumber_path="config/sumber.json",
             musik_path="musik/licenses.json", drive_cfg_path="config/drive.json",
             manifests_dir="state/manifests", work_root=".kerja", font="DejaVu Sans",
             job_id=None, artifact_only=False):
    """Track the manager lifecycle even when setup or any pipeline stage fails."""
    return _run_with_activity(
        "manajer", _jalankan, topik, pilar, usia, sumber_path,
        musik_path, drive_cfg_path, manifests_dir, work_root, font, job_id, artifact_only
    )

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--topik", default="")
    ap.add_argument("--pilar", default="", choices=[""] + CFG["pilar"])
    ap.add_argument("--usia", default="2-5 tahun")
    ap.add_argument("--sumber", default="config/sumber.json")
    ap.add_argument("--musik", default="musik/licenses.json")
    ap.add_argument("--drive-config", default="config/drive.json")
    ap.add_argument("--manifests", default="state/manifests")
    ap.add_argument("--work-root", default=".kerja")
    ap.add_argument("--artifact-only", action="store_true",
                    help="Simpan hasil QC lokal untuk GitHub Actions artifact; jangan gunakan Drive.")
    x = ap.parse_args(argv)
    hasil = jalankan(x.topik, x.pilar, x.usia, x.sumber, x.musik, x.drive_config,
                     x.manifests, x.work_root, artifact_only=x.artifact_only)
    print(json.dumps(hasil, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
