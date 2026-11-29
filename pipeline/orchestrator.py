"""Orkestrator online v8: riset -> skrip & penjaga -> produksi -> QC -> Google Drive review.
Publisher YouTube tetap terpisah dan hanya berjalan setelah rekonsiliasi approval.
"""
import argparse
import json
import os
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
from .suara import edge_tts_sintesis

WIB = timezone(timedelta(hours=7))
ROOT = Path(__file__).resolve().parent.parent


def _wib():
    return datetime.now(WIB).isoformat(timespec="seconds")


def _json_file(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def jalankan(topik="", pilar="", usia="2-5 tahun", sumber_path="config/sumber.json",
             musik_path="musik/licenses.json", drive_cfg_path="config/drive.json",
             manifests_dir="state/manifests", work_root=".kerja", font="DejaVu Sans"):
    sumber = _json_file(sumber_path)
    lisensi = _json_file(musik_path)
    drive_cfg = _json_file(drive_cfg_path)
    for key in ("menunggu", "disetujui", "ditolak", "pemilik"):
        if not isinstance(drive_cfg.get(key), str) or not drive_cfg[key].strip() or "GANTI" in drive_cfg[key].upper():
            raise RuntimeError(f"config/drive.json: {key} belum dikonfigurasi")
    kred = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON")
    if not kred:
        raise RuntimeError("GitHub Secret GOOGLE_SERVICE_ACCOUNT_JSON belum diatur")
    if not os.environ.get("PEXELS_API_KEY"):
        raise RuntimeError("PEXELS_API_KEY belum diatur")
    rantai = bangun_rantai()
    if not rantai:
        raise RuntimeError("Tidak ada LLM provider aktif; isi API key dan model di config/pipeline.json")
    cache = ROOT / ".cache" / "llm"
    router_penulis = Router(rantai, cache)
    router_penilai = Router(rantai[::-1] if len(rantai) > 1 else rantai, cache)
    manifests_dir = Path(manifests_dir)
    manifests_dir.mkdir(parents=True, exist_ok=True)
    terdahulu = []
    for p in manifests_dir.glob("*.json"):
        try:
            terdahulu.append(_json_file(p))
        except (OSError, ValueError):
            continue
    brief = teliti(router_penulis, sumber, topik, pilar, usia, judul_terbaru(terdahulu))
    job_id = id_job()
    konteks_penulisan = (brief["topik"] + "\nSudut bahasan: " + brief["sudut_bahasan"] + "\nPoin dari sumber terkurasi: " + json.dumps(brief["poin_berdasar_sumber"], ensure_ascii=False) + "\nHindari: " + json.dumps(brief.get("hal_yang_harus_dihindari", []), ensure_ascii=False))
    hasil_jaga = jaga_skrip(router_penulis, router_penilai, job_id, konteks_penulisan, brief["pilar"], brief["usia"], sumber)
    skrip = hasil_jaga["skrip"]
    # Konteks riset dicatat untuk audit; klaim final tetap diperiksa oleh Penjaga.
    musik_id = os.environ.get("MUSIC_ID", "")
    if not musik_id or musik_id not in lisensi:
        raise RuntimeError("MUSIC_ID harus menunjuk entri yang ada di musik/licenses.json")
    workdir = Path(work_root) / job_id
    workdir.mkdir(parents=True, exist_ok=True)
    hasil_video = produksi_video(skrip, workdir, musik_id, lisensi, cari_klip, unduh,
                                 [("edge_tts", edge_tts_sintesis)], folder_musik="musik", font=font)
    qc = periksa_video(hasil_video["video_path"])
    subtitle = workdir / "sub.ass"
    if not subtitle.is_file() or subtitle.stat().st_size == 0:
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
    # Simpan draft manifes lebih dahulu untuk jejak audit lokal runner; upload hanya setelah QC lolos.
    from .drive import DriveNyata
    drive = DriveNyata(json.loads(kred))
    final = antar_ke_review(manifes, hasil_video["video_path"], drive, drive_cfg["menunggu"], now)
    # Simpan manifes hanya setelah unggah Drive berhasil dan checksum diverifikasi.
    simpan_manifes(manifests_dir / f"{job_id}.json", final)
    return {"id": job_id, "title": skrip["judul"], "status": final["status"],
            "stage": final["stage"], "drive_url": final["url"], "qc": qc,
            "llm_penulis": hasil_jaga["penulis"], "llm_penilai": hasil_jaga["penilai"],
            "riset": brief["penyedia"], "tts": production["tts_provider"]}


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
    x = ap.parse_args(argv)
    hasil = jalankan(x.topik, x.pilar, x.usia, x.sumber, x.musik, x.drive_config, x.manifests, x.work_root)
    print(json.dumps(hasil, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
