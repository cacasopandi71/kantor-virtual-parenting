"""Upload pratinjau YouTube PRIVATE untuk review CEO setelah paket ada di Drive Menunggu-Review.

Modul ini hanya memakai scope YouTube yang sudah ada (youtube.upload + youtube.readonly).
Tidak ada operasi update privacy atau delete melalui API.
"""
import argparse
import json
import os
import shlex
import subprocess
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .production import periksa_produksi, sha256_berkas
from .remotion_review_gate import validate_remotion_review_gate, RemotionReviewGateError
from .publisher import (
    bangun_deskripsi,
    bangun_judul,
    _ref_manifes,
    _verifikasi_video_private,
    UnggahPerluRekonsiliasi,
    VerifikasiYouTubeGagal,
)
from .review import simpan_manifes
from .drive import buat_drive_dari_env
from .youtube import YouTubeNyata


class PratinjauTidakSah(RuntimeError):
    """Paket atau state pratinjau tidak memenuhi syarat."""


def _verifikasi_info(info, file_id, name, folder_id, mime):
    if not isinstance(info, dict):
        raise PratinjauTidakSah("Metadata Drive tidak valid.")
    if (
        info.get("id") not in (None, file_id)
        or info.get("trashed")
        or folder_id not in (info.get("parents") or [])
        or info.get("name") != name
        or info.get("mimeType") not in (None, mime)
    ):
        raise PratinjauTidakSah(
            f"Berkas {name} tidak berada di Menunggu-Review atau metadata tidak cocok."
        )


def _verifikasi_paket(m, drive, cfg, workdir):
    if m.get("stage") != "ceo" or m.get("status") != "waiting":
        raise PratinjauTidakSah("Manifes harus berada pada tahap ceo/status waiting.")
    ident = m.get("id")
    v = m.get("video") or {}
    md = m.get("manifest_drive") or {}
    folder = cfg.get("menunggu")
    if not ident or not folder or not v.get("file_id") or not v.get("sha256") or not md.get("file_id"):
        raise PratinjauTidakSah("ID, folder Menunggu-Review, video, checksum, atau manifest Drive tidak lengkap.")

    video_info = drive.info(v["file_id"])
    manifest_info = drive.info(md["file_id"])
    _verifikasi_info(video_info, v["file_id"], f"{ident}.mp4", folder, "video/mp4")
    _verifikasi_info(manifest_info, md["file_id"], f"{ident}.json", folder, "application/json")

    video_path = Path(workdir) / f"{ident}.preview.mp4"
    manifest_path = Path(workdir) / f"{ident}.drive-manifest.json"
    video_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        drive.unduh(v["file_id"], video_path)
        drive.unduh(md["file_id"], manifest_path)
        if video_path.stat().st_size <= 100_000:
            raise PratinjauTidakSah("Video terlalu kecil untuk dianggap hasil render yang valid.")
        if sha256_berkas(video_path) != v["sha256"]:
            raise PratinjauTidakSah("SHA-256 video Drive tidak cocok dengan manifes.")
        companion = json.loads(manifest_path.read_text(encoding="utf-8"))
        cv = companion.get("video") or {}
        if (
            companion.get("id") != ident
            or companion.get("stage") != "ceo"
            or companion.get("status") != "waiting"
            or cv.get("file_id") != v["file_id"]
            or cv.get("sha256") != v["sha256"]
        ):
            raise PratinjauTidakSah("Manifest pendamping Drive tidak cocok dengan paket yang diminta.")
        masalah = periksa_produksi(m)
        if masalah:
            raise PratinjauTidakSah("; ".join(masalah))
        try:
            validate_remotion_review_gate(m, video_path)
        except RemotionReviewGateError as exc:
            raise PratinjauTidakSah(str(exc)) from exc
        return video_path
    except Exception:
        video_path.unlink(missing_ok=True)
        raise
    finally:
        manifest_path.unlink(missing_ok=True)


def unggah_pratinjau(m, drive, yt, cfg, workdir, simpan, now):
    """Upload sekali ke PRIVATE; retry hanya mengadopsi video yang sudah ditemukan."""
    ref = _ref_manifes(m)
    p = m.get("preview_upload") or {}
    state = p.get("status")
    yid = m.get("youtube_id")

    if state == "selesai":
        if not isinstance(yid, str) or not yid.strip():
            raise PratinjauTidakSah("State selesai wajib memiliki youtube_id.")
        status = yt.status(yid)
        if not isinstance(status, dict) or status.get("privasi") != "private":
            raise VerifikasiYouTubeGagal("Video tidak lagi terverifikasi PRIVATE.")
        if status.get("pemrosesan") != "succeeded":
            raise VerifikasiYouTubeGagal("Video belum selesai diproses YouTube.")
        return m, "sudah_private"

    if state not in (None, "", "mengunggah", "menunggu_pemrosesan"):
        raise PratinjauTidakSah(f"Status preview tidak dikenal: {state}")

    video_path = _verifikasi_paket(m, drive, cfg, workdir)
    try:
        if state == "menunggu_pemrosesan":
            if not isinstance(yid, str) or not yid.strip():
                raise PratinjauTidakSah("Status menunggu_pemrosesan wajib memiliki youtube_id.")
        elif state == "mengunggah":
            # Upload sebelumnya mungkin diterima server sebelum runner terputus.
            # Tidak pernah memulai upload kedua ketika hasil sebelumnya ambigu.
            yid = yt.cari_ref(ref)
            if not yid:
                raise UnggahPerluRekonsiliasi(
                    "Intent upload tersimpan tetapi video belum ditemukan. Periksa YouTube Studio; jangan upload ulang otomatis."
                )
        else:
            # Cegah duplikasi jika video sudah ada tetapi state lokal tertinggal.
            yid = yt.cari_ref(ref)
            if not yid:
                niat = dict(
                    m,
                    preview_upload={"status": "mengunggah", "ref": ref, "started_at": now},
                )
                simpan(niat)
                m = niat
                yid = yt.unggah(
                    video_path,
                    bangun_judul(m),
                    bangun_deskripsi(m, ref),
                    kategori="26",
                    untuk_anak=False,
                )
                if not isinstance(yid, str) or not yid.strip():
                    raise PratinjauTidakSah("YouTube tidak mengembalikan ID video yang valid.")

        menunggu = dict(
            m,
            youtube_id=yid,
            preview_upload={"status": "menunggu_pemrosesan", "ref": ref, "started_at": (m.get("preview_upload") or {}).get("started_at", now)},
            preview_url=f"https://www.youtube.com/watch?v={yid}",
            note="Video diunggah PRIVATE untuk verifikasi CEO. Tetap PRIVATE sampai keputusan CEO.",
            updated_at=now,
        )
        simpan(menunggu)
        status = _verifikasi_video_private(yt, yid)
        if status is None:
            return menunggu, "menunggu_pemrosesan"
        selesai = dict(
            menunggu,
            preview_upload={"status": "selesai", "ref": ref, "started_at": menunggu["preview_upload"]["started_at"], "verified_at": now, "privacy": "private"},
        )
        simpan(selesai)
        return selesai, "diunggah_private"
    finally:
        video_path.unlink(missing_ok=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Upload pratinjau YouTube PRIVATE untuk verifikasi CEO.")
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--config", default="config/drive.json")
    ap.add_argument("--workdir", default=tempfile.gettempdir())
    ap.add_argument("--after-save", default="")
    args = ap.parse_args(argv)

    path = Path(args.manifest)
    m = json.loads(path.read_text(encoding="utf-8"))
    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    drive = buat_drive_dari_env()
    yt = YouTubeNyata(
        os.environ.get("YT_CLIENT_ID"),
        os.environ.get("YT_CLIENT_SECRET"),
        os.environ.get("YT_REFRESH_TOKEN"),
        os.environ.get("YT_EXPECTED_CHANNEL_ID"),
    )

    os.environ["CONTENT_ID"] = str(m.get("id") or "")

    def save(updated):
        simpan_manifes(path, updated)
        if args.after_save:
            result = subprocess.run(shlex.split(args.after_save), check=False)
            if result.returncode:
                raise RuntimeError("Penyimpanan state ke repository gagal.")

    updated, action = unggah_pratinjau(
        m, drive, yt, cfg, args.workdir, save,
        now=datetime.now(timezone(timedelta(hours=7))).isoformat(timespec="seconds"),
    )
    print(f"Preview Publisher: {action}; status={updated.get('preview_upload', {}).get('status')}; youtube_id={updated.get('youtube_id', '')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
