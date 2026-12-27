"""Upload pratinjau YouTube PRIVATE langsung dari GitHub Actions Artifact.

Tidak memakai Google Drive. Manifest pendamping dan MP4 harus berasal dari
artifact render yang sama, cocok ID/checksum, serta lolos production + Remotion gate.
"""
import argparse
import json
import os
import shlex
import subprocess
import time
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
from .youtube import YouTubeNyata


class PratinjauTidakSah(RuntimeError):
    """Paket artifact atau state pratinjau tidak memenuhi persyaratan."""


def verifikasi_artifact(m, video_path):
    if not isinstance(m, dict) or m.get("stage") != "ceo" or m.get("status") != "waiting":
        raise PratinjauTidakSah("Manifes artifact harus berada pada tahap ceo/status waiting.")
    ident = m.get("id")
    video = m.get("video") or {}
    if not isinstance(ident, str) or not ident.strip():
        raise PratinjauTidakSah("ID konten tidak valid.")
    if video.get("filename") != Path(video_path).name:
        raise PratinjauTidakSah("Nama MP4 tidak cocok dengan referensi video pada manifest.")
    path = Path(video_path)
    if not path.is_file() or path.stat().st_size <= 100_000:
        raise PratinjauTidakSah("MP4 artifact tidak ditemukan atau terlalu kecil.")
    if type(video.get("size_bytes")) is not int or video["size_bytes"] != path.stat().st_size:
        raise PratinjauTidakSah("Ukuran MP4 tidak cocok dengan manifest artifact.")
    expected = video.get("sha256")
    if not isinstance(expected, str) or len(expected) != 64 or sha256_berkas(path) != expected:
        raise PratinjauTidakSah("SHA-256 MP4 tidak cocok dengan manifest artifact.")
    masalah = periksa_produksi(m)
    if masalah:
        raise PratinjauTidakSah("; ".join(masalah))
    try:
        validate_remotion_review_gate(m, path)
    except RemotionReviewGateError as exc:
        raise PratinjauTidakSah(str(exc)) from exc
    return path


def unggah_pratinjau_artifact(m, video_path, yt, simpan, now):
    """Upload sekali ke PRIVATE; retry tidak pernah membuat unggahan duplikat."""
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

    verifikasi_artifact(m, video_path)
    if state == "menunggu_pemrosesan":
        if not isinstance(yid, str) or not yid.strip():
            raise PratinjauTidakSah("Status menunggu_pemrosesan wajib memiliki youtube_id.")
    elif state == "mengunggah":
        yid = yt.cari_ref(ref)
        if not yid:
            raise UnggahPerluRekonsiliasi(
                "Intent upload tersimpan tetapi video belum ditemukan. Periksa YouTube Studio; jangan upload ulang otomatis."
            )
    else:
        yid = yt.cari_ref(ref)
        if not yid:
            intent = dict(m, preview_upload={"status": "mengunggah", "ref": ref, "started_at": now})
            simpan(intent)
            m = intent
            yid = yt.unggah(
                video_path, bangun_judul(m), bangun_deskripsi(m, ref),
                kategori="26", untuk_anak=False,
            )
            if not isinstance(yid, str) or not yid.strip():
                raise PratinjauTidakSah("YouTube tidak mengembalikan ID video yang valid.")

    menunggu = dict(
        m,
        youtube_id=yid,
        preview_upload={
            "status": "menunggu_pemrosesan",
            "ref": ref,
            "started_at": (m.get("preview_upload") or {}).get("started_at", now),
        },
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
        preview_upload={
            "status": "selesai",
            "ref": ref,
            "started_at": menunggu["preview_upload"]["started_at"],
            "verified_at": now,
            "privacy": "private",
        },
    )
    simpan(selesai)
    return selesai, "diunggah_private"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Upload preview YouTube PRIVATE dari GitHub Actions Artifact.")
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--video", required=True)
    ap.add_argument("--after-save", default="")
    args = ap.parse_args(argv)

    path = Path(args.manifest)
    m = json.loads(path.read_text(encoding="utf-8"))
    video_path = verifikasi_artifact(m, args.video)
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

    updated, action = unggah_pratinjau_artifact(
        m, video_path, yt, save,
        now=datetime.now(timezone(timedelta(hours=7))).isoformat(timespec="seconds"),
    )
    print(
        f"Preview Publisher: {action}; "
        f"status={updated.get('preview_upload', {}).get('status')}; "
        f"youtube_id={updated.get('youtube_id', '')}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
