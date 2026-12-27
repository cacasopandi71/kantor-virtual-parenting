"""Rekonsiliasi eksplisit untuk manifes yang tertinggal pada status mengunggah.

Skrip ini hanya membuka kembali percobaan jika YouTube API berhasil memeriksa
seluruh playlist dan tidak menemukan ref yang tepat. Tidak pernah mengunggah.
"""
import argparse
import json
import os
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

# Saat file dijalankan langsung (python scripts/...), Python menempatkan
# direktori scripts/ pada sys.path, bukan root repository. Tambahkan root
# agar paket pipeline dapat diimpor secara konsisten di GitHub Actions.
ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from pipeline.youtube import YouTubeNyata, RefYouTubeDuplikat, YouTubeOAuthRefreshError

KONFIRMASI = "SAYA MEMASTIKAN VIDEO TIDAK ADA DI YOUTUBE STUDIO"


def rekonsiliasi(path, yt, konfirmasi, now=None):
    if konfirmasi != KONFIRMASI:
        raise ValueError("Konfirmasi eksplisit tidak cocok; manifes tidak diubah.")

    path = Path(path)
    m = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(m, dict) or not m.get("id"):
        raise ValueError("Manifes tidak valid.")
    if m.get("youtube_id") not in (None,):
        raise ValueError("youtube_id sudah tercatat; pemulihan ditolak.")
    p = m.get("publikasi")
    if not isinstance(p, dict) or p.get("status") != "mengunggah":
        raise ValueError("Hanya status mengunggah yang dapat direkonsiliasi.")
    ref = f"kv-{m['id']}"
    if p.get("ref") != ref:
        raise ValueError("Referensi publikasi tidak cocok; pemulihan ditolak.")

    # cari_ref memverifikasi kanal dan seluruh halaman playlist. Error API,
    # OAuth, atau ref duplikat harus menghentikan proses tanpa mengubah file.
    video_id = yt.cari_ref(ref)
    if video_id:
        raise RuntimeError(
            f"Video dengan ref ditemukan (ID: {video_id}); gunakan Publisher "
            "normal untuk mengadopsinya, bukan pemulihan unggah ulang."
        )

    waktu = now or datetime.now(
        timezone(timedelta(hours=7))
    ).isoformat(timespec="seconds")
    riwayat = m.get("riwayat_rekonsiliasi")
    if not isinstance(riwayat, list):
        riwayat = []
    riwayat.append({
        "waktu": waktu,
        "ref": ref,
        "hasil": "tidak_ditemukan_di_seluruh_playlist_youtube",
        "sumber": "YouTube Data API uploads playlist",
        "konfirmasi_ceo": True,
        "catatan": "CEO mengonfirmasi video tidak ada di YouTube Studio.",
    })
    m["riwayat_rekonsiliasi"] = riwayat
    # Hapus status in-flight, bukan riwayatnya. Publisher akan menyimpan
    # niat mengunggah baru sebelum memulai resumable upload.
    m["publikasi"] = {"status": None, "ref": ref}
    path.write_text(
        json.dumps(m, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"{m['id']}: rekonsiliasi aman; audit tersimpan; siap untuk Publisher.")
    return m


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--confirm", required=True)
    x = ap.parse_args(argv)
    required = ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN", "YT_EXPECTED_CHANNEL_ID")
    missing = [key for key in required if not os.environ.get(key)]
    if missing:
        print("Konfigurasi YouTube belum lengkap: " + ", ".join(missing), file=sys.stderr)
        return 1
    try:
        yt = YouTubeNyata(
            os.environ["YT_CLIENT_ID"],
            os.environ["YT_CLIENT_SECRET"],
            os.environ["YT_REFRESH_TOKEN"],
            os.environ["YT_EXPECTED_CHANNEL_ID"],
        )
        rekonsiliasi(x.manifest, yt, x.confirm)
        return 0
    except RefYouTubeDuplikat as exc:
        print(f"DITOLAK: ref duplikat ({len(exc.video_ids)} video).", file=sys.stderr)
    except YouTubeOAuthRefreshError as exc:
        print(f"OAUTH_REFRESH_GAGAL kode={exc.code}", file=sys.stderr)
    except Exception as exc:
        print(f"REKONSILIASI_DIHENTIKAN: {type(exc).__name__}: {exc}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
