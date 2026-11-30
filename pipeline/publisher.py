
"""Publisher YouTube v8.1.

Aturan keamanan:
- Keputusan persetujuan diverifikasi melalui Google Drive.
- Klaim approval pada manifes tidak cukup tanpa pemeriksaan Drive.
- SHA-256 berkas dihitung ulang setelah diunduh.
- Unggahan selalu private.
- Niat unggah harus disimpan secara tahan lama sebelum unggah.
- Jika proses sebelumnya terputus, cari video menggunakan ref.
- Jika ref tidak ditemukan, jangan unggah ulang otomatis.
- Jika ref ditemukan lebih dari sekali, hentikan proses.
- Kondisi yang tidak pasti harus dihentikan untuk rekonsiliasi manual.
- Manifes dengan youtube_id hanya dilewati jika status akhirnya konsisten.
- Mode simulasi tidak menghubungi YouTube dan tidak mengubah manifes.
"""

import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .production import sha256_berkas
from .review import _pintu


DISCLAIMER = (
    "Informasi ini bersifat umum dan bukan pengganti "
    "konsultasi dengan dokter atau psikolog."
)


class PersetujuanTidakSah(Exception):
    """Persetujuan atau berkas tidak memenuhi persyaratan keamanan."""


class UnggahPerluRekonsiliasi(Exception):
    """Hasil unggahan sebelumnya belum dapat dipastikan."""


class StatusPublikasiTidakSah(Exception):
    """Status publikasi pada manifes tidak konsisten."""


class VerifikasiYouTubeGagal(RuntimeError):
    """Status video di YouTube tidak dapat diverifikasi dengan aman."""


def _wib():
    return datetime.now(
        timezone(timedelta(hours=7))
    ).isoformat(timespec="seconds")


def _aman(t):
    return re.sub(r"[<>]", "", str(t or "")).strip()


def _ref_manifes(m):
    """Membangun ref yang terikat pada ID manifes."""

    identitas = m.get("id")

    if not isinstance(identitas, str) or not identitas.strip():
        raise StatusPublikasiTidakSah(
            "ID manifes kosong atau tidak valid"
        )

    return f"kv-{identitas}"


def _sudah_diunggah(m):
    """Memvalidasi catatan unggahan yang sudah selesai.

    Mengembalikan True jika manifes sudah mempunyai youtube_id
    dan catatan publikasinya konsisten.

    Mengembalikan False jika belum mempunyai youtube_id.

    Menolak manifes yang memiliki youtube_id tetapi catatan
    publikasinya tidak lengkap atau tidak cocok.
    """

    yid = m.get("youtube_id")

    if yid is None or yid == "":
        return False

    if not isinstance(yid, str) or not yid.strip():
        raise StatusPublikasiTidakSah(
            "youtube_id kosong atau tidak valid"
        )

    publikasi = m.get("publikasi")

    if not isinstance(publikasi, dict):
        raise StatusPublikasiTidakSah(
