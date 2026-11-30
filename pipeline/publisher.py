
"""Publisher YouTube v8.1.

Aturan keamanan:
- Keputusan persetujuan diverifikasi melalui Google Drive.
- Klaim approval pada manifes tidak cukup tanpa pemeriksaan Drive.
- SHA-256 berkas dihitung ulang setelah diunduh.
- Unggahan selalu private.
- Niat unggah harus disimpan secara tahan lama sebelum unggah.
- Jika proses sebelumnya terputus, cari video menggunakan ref.
- Jika ref tidak ditemukan, jangan unggah ulang otomatis.
- Kondisi yang tidak pasti harus dihentikan untuk rekonsiliasi manual.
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


def _wib():
    return datetime.now(
        timezone(timedelta(hours=7))
    ).isoformat(timespec="seconds")


def _aman(t):
    return re.sub(r"[<>]", "", str(t or "")).strip()


def bangun_judul(m):
    j = _aman(m["title"])
    return j if len(j) <= 100 else j[:99].rstrip() + "…"


def bangun_deskripsi(m, ref):
    p = m.get("production") or {}

    bagian = [_aman(m["title"])]

    if p.get("sumber_fakta"):
        bagian.append(
            "Rujukan:\n"
            + "\n".join(
                f"- {s['lembaga']}: {s['url']}"
                for s in p["sumber_fakta"]
            )
        )

    bagian += [
        DISCLAIMER,
        _aman(p.get("credits", "")),
        f"(ref: {ref})",
    ]

    return "\n\n".join(bagian)


def verifikasi_persetujuan(
    m,
    drive,
    cfg,
    workdir,
    izin_longgar=False,
):
    """Verifikasi persetujuan Drive dan integritas berkas."""

    if m.get("status") != "approved" or m.get("stage") != "publisher":
        raise PersetujuanTidakSah(
            "manifes bukan status approved di tahap publisher"
        )

    v = m.get("video") or {}
    a = m.get("approval") or {}

    if (
        not v.get("file_id")
        or not v.get("sha256")
        or a.get("decision") != "approved"
        or a.get("file_id") != v.get("file_id")
        or a.get("sha256") != v.get("sha256")
    ):
        raise PersetujuanTidakSah(
            "catatan persetujuan di manifes tidak konsisten"
        )

    folder_disetujui = cfg.get("disetujui")

    if not folder_disetujui:
        raise PersetujuanTidakSah(
            "folder Disetujui tidak dikonfigurasi"
        )

    info = drive.info(v["file_id"])

    if (
        info.get("trashed")
        or folder_disetujui not in (info.get("parents") or [])
    ):
        raise PersetujuanTidakSah(
            "berkas tidak berada di folder Disetujui"
        )

    # Pastikan robot tidak memiliki kemampuan menulis
    # ke folder keputusan pemilik.
    _pintu(drive, folder_disetujui, izin_longgar)

    path = Path(workdir) / f"{m['id']}.unggah.mp4"

    try:
        drive.unduh(v["file_id"], path)

        checksum = sha256_berkas(path)

        if checksum != v["sha256"]:
            raise PersetujuanTidakSah(
                "sha256 berkas berbeda dari yang disetujui; "
                "tinjau ulang"
            )

        return path

    except Exception:
        path.unlink(missing_ok=True)
        raise


def simulasikan(
    m,
    drive,
    cfg,
    workdir,
    izin_longgar=False,
):
    """Memeriksa kelayakan unggah tanpa mengunggah atau menyimpan.

    Mengembalikan (manifes, aksi).

    Simulasi:
    - Memverifikasi persetujuan Drive.
    - Menghitung ulang checksum video.
    - Memeriksa konsistensi status publikasi.
    - Tidak membuat koneksi YouTube.
    - Tidak memanggil fungsi simpan.
    - Tidak mengubah manifes.
    """

    # Video yang sudah mempunyai ID tidak perlu diunggah lagi.
    if m.get("youtube_id"):
        return m, "sudah_memiliki_youtube_id"

    publikasi = m.get("publikasi") or {}
    status_sebelumnya = publikasi.get("status")

    if status_sebelumnya not in (None, "", "mengunggah"):
        raise StatusPublikasiTidakSah(
            f"status publikasi tidak dapat diproses: "
            f"{status_sebelumnya}"
        )

    ref = f"kv-{m['id']}"

    if status_sebelumnya == "mengunggah":
        if publikasi.get("ref") != ref:
            raise StatusPublikasiTidakSah(
                "ref pada status mengunggah tidak cocok "
                "dengan ID manifes"
            )

        # Simulasi tidak boleh menyimpulkan bahwa video
        # belum ada di YouTube karena tidak menghubungi API.
        raise UnggahPerluRekonsiliasi(
            "manifes masih berstatus mengunggah. "
            "Simulasi tidak memeriksa YouTube. "
            "Perlu rekonsiliasi manual terlebih dahulu."
        )

    path = verifikasi_persetujuan(
        m,
        drive,
        cfg,
        workdir,
        izin_longgar,
    )

    try:
        # Tidak ada unggahan, perubahan manifes,
        # atau pemanggilan fungsi simpan di sini.
        return m, "siap_disimulasikan"

    finally:
        path.unlink(missing_ok=True)


def publikasikan(
    m,
    drive,
    yt,
    cfg,
    workdir,
    simpan,
    now=None,
    publish_at=None,
    izin_longgar=False,
    kategori="26",
    untuk_anak=False,
):
    """Mengembalikan (manifes_baru, aksi).

    simpan(manifes) wajib menyimpan perubahan secara tahan lama.
    Jika penyimpanan gagal, unggahan tidak boleh dilakukan.

    Jika status sebelumnya mengunggah tetapi ref belum ditemukan,
    proses dihentikan untuk rekonsiliasi manual.
    """

    now = now or _wib()

    # Video yang sudah memiliki ID tidak boleh diunggah ulang.
    if m.get("youtube_id"):
        return m, "sudah"

    publikasi = m.get("publikasi") or {}
    status_sebelumnya = publikasi.get("status")

    # Hanya status yang dikenal yang boleh diproses.
    if status_sebelumnya not in (None, "", "mengunggah"):
        raise StatusPublikasiTidakSah(
            f"status publikasi tidak dapat diproses: "
            f"{status_sebelumnya}"
        )

    ref = f"kv-{m['id']}"

    # Jika sudah pernah memulai unggah, ref harus cocok.
    if status_sebelumnya == "mengunggah":
        if publikasi.get("ref") != ref:
            raise StatusPublikasiTidakSah(
                "ref pada status mengunggah tidak cocok "
                "dengan ID manifes"
            )

    path = verifikasi_persetujuan(
        m,
        drive,
        cfg,
        workdir,
        izin_longgar,
    )

    try:
        yid = None

        if status_sebelumnya == "mengunggah":
            # Jangan langsung mengunggah ulang.
            # Cari hasil unggahan sebelumnya.
            yid = yt.cari_ref(ref)

            if not yid:
                raise UnggahPerluRekonsiliasi(
                    "status sebelumnya masih mengunggah, "
                    "tetapi video dengan ref tersebut belum "
                    "ditemukan di YouTube. Tidak dilakukan "
                    "unggah ulang otomatis. Periksa YouTube "
                    "Studio dan riwayat unggahan terlebih dahulu."
                )

            aksi = "diadopsi"

        else:
            # Simpan niat unggah sebelum menghubungi YouTube.
            niat = dict(
                m,
                publikasi={
                    "status": "mengunggah",
                    "ref": ref,
                    "mulai": now,
                },
            )

            simpan(niat)

            # Unggahan hanya dilakukan setelah simpan berhasil.
            yid = yt.unggah(
                path,
                bangun_judul(m),
                bangun_deskripsi(m, ref),
                publish_at=publish_at,
                kategori=kategori,
                untuk_anak=untuk_anak,
            )

            if not yid:
                raise RuntimeError(
                    "YouTube tidak mengembalikan ID video"
                )

            aksi = "diunggah"

        catatan = (
            "Diunggah private, terjadwal tayang " + publish_at
            if publish_at
            else (
                "Diunggah private, menunggu Anda "
                "menayangkan di YouTube Studio"
            )
        )

        baru = dict(
            m,
            youtube_id=yid,
            status="scheduled",
            note=catatan,
            updated_at=now,
            publikasi={
                "status": "selesai",
                "ref": ref,
            },
        )

        # Simpan ID video secara tahan lama.
        simpan(baru)

        return baru, aksi

    finally:
        path.unlink(missing_ok=True)


def sinkron_tayang(m, yt, now=None):
    """Sinkronisasi status penayangan dari YouTube."""

    if m.get("status") != "scheduled" or not m.get("youtube_id"):
        return m, "lewati"

    now = now or _wib()
    s = yt.status(m["youtube_id"])

    if s is None:
        return (
            dict(
                m,
                status="error",
                note="Video tidak ditemukan di YouTube",
                updated_at=now,
            ),
            "hilang",
        )

    if s.get("unggah") in ("failed", "rejected", "deleted"):
        return (
            dict(
                m,
                status="error",
                note=f"YouTube melaporkan unggahan {s['unggah']}",
                updated_at=now,
            ),
            "gagal",
        )

    if s.get("privasi") == "public":
        return (
            dict(
                m,
                status="published",
                note="Tayang",
                updated_at=now,
            ),
            "tayang",
        )

    return m, "belum"


def main(argv=None):
    import argparse
    import json
    import os
    import shlex
    import subprocess
    import sys
    import tempfile

    from .drive import buat_drive_dari_env
    from .review import (
        PintuTerbuka,
        muat_manifes,
        simpan_manifes,
    )

    ap = argparse.ArgumentParser(
        description="Publisher YouTube v8.1"
    )

    ap.add_argument(
        "perintah",
        choices=["simulasi", "unggah", "sinkron"],
    )

    ap.add_argument(
        "--manifests",
        required=True,
    )

    ap.add_argument(
        "--config",
        default="config/drive.json",
    )

    ap.add_argument(
        "--publish-at",
        help=(
            "Waktu tayang ISO-8601 (UTC disarankan). "
            "Kosong berarti tetap private."
        ),
    )

    ap.add_argument(
        "--izin-longgar",
        action="store_true",
    )

    ap.add_argument(
        "--setelah-simpan",
        help=(
            "Perintah tanpa shell setelah setiap simpan. "
            "Kegagalan perintah menghentikan proses."
        ),
    )

    x = ap.parse_args(argv)

    cfg = json.loads(
        Path(x.config).read_text(encoding="utf-8")
    )

    # Mode simulasi hanya membutuhkan koneksi Drive.
    # Tidak membuat klien YouTube dan tidak membutuhkan
    # OAuth YouTube.
    drive = (
        buat_drive_dari_env()
        if x.perintah in ("unggah", "simulasi")
        else None
    )

    yt = None

    if x.perintah in ("unggah", "sinkron"):
        from .youtube import YouTubeNyata

        yt = YouTubeNyata(
            os.environ["YT_CLIENT_ID"],
            os.environ["YT_CLIENT_SECRET"],
            os.environ["YT_REFRESH_TOKEN"],
        )

    kode = 0
    jumlah_diperiksa = 0
    jumlah_siap = 0
    jumlah_dilewati = 0

    with tempfile.TemporaryDirectory() as d:
        for p, m in muat_manifes(x.manifests):

            def simpan(baru, p=p):
                simpan_manifes(p, baru)

                if x.setelah_simpan:
                    subprocess.run(
                        shlex.split(x.setelah_simpan),
                        check=True,
                    )

            try:
                if x.perintah == "simulasi":
                    if m.get("status") != "approved":
                        jumlah_dilewati += 1
                        continue

                    jumlah_diperiksa += 1

                    _, aksi = simulasikan(
                        m,
                        drive,
                        cfg,
                        d,
                        izin_longgar=x.izin_longgar,
                    )

                    if aksi == "siap_disimulasikan":
                        jumlah_siap += 1
                        print(
                            f"{m['id']}: SIAP - lolos pemeriksaan. "
                            "Tidak ada unggahan."
                        )
                    else:
                        jumlah_dilewati += 1
                        print(
                            f"{m['id']}: {aksi}",
                            file=sys.stderr,
                        )

                elif x.perintah == "unggah":
                    if m.get("status") != "approved":
                        continue

                    _, aksi = publikasikan(
                        m,
                        drive,
                        yt,
                        cfg,
                        d,
                        simpan,
                        publish_at=x.publish_at,
                        izin_longgar=x.izin_longgar,
                    )

                    print(f"{m['id']}: {aksi}")

                else:
                    baru, aksi = sinkron_tayang(m, yt)

                    if baru is not m:
                        simpan(baru)

                    print(f"{m['id']}: {aksi}")

            except UnggahPerluRekonsiliasi as e:
                print(
                    f"{m['id']}: PERLU REKONSILIASI MANUAL: {e}",
                    file=sys.stderr,
                )

                # Hentikan seluruh batch agar tidak ada
                # unggahan lain saat kondisi belum pasti.
                kode = 2
                break

            except (
                PersetujuanTidakSah,
                PintuTerbuka,
                StatusPublikasiTidakSah,
            ) as e:
                print(
                    f"{m['id']}: DITOLAK: {e}",
                    file=sys.stderr,
                )

                kode = 1

                # Kondisi keamanan gagal: hentikan batch.
                break

            except Exception as e:
                print(
                    f"{m['id']}: GALAT {type(e).__name__}",
                    file=sys.stderr,
                )

                # Jangan memproses manifes lain setelah
                # kesalahan yang mungkin terkait unggahan.
                kode = 1
                break

    if x.perintah == "simulasi":
        print()
        print("========== HASIL SIMULASI PUBLISHER ==========")
        print(f"Manifes approved diperiksa : {jumlah_diperiksa}")
        print(f"Video lolos pemeriksaan    : {jumlah_siap}")
        print(f"Manifes dilewati           : {jumlah_dilewati}")
        print("Unggahan YouTube           : TIDAK DILAKUKAN")
        print("Perubahan manifes           : TIDAK DILAKUKAN")
        print("==============================================")

    return kode


if __name__ == "__main__":
    raise SystemExit(main())
