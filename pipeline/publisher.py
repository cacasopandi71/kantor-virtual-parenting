
"""Publisher YouTube v8.1.

Aturan keamanan:
- Keputusan persetujuan harus memiliki tanda tangan HMAC dari endpoint CEO dashboard.
- Video dan JSON pendamping harus berada di folder Disetujui.
- SHA-256 berkas dihitung ulang setelah diunduh.
- Unggahan otomatis selalu PRIVATE; CEO memublikasikan secara manual melalui YouTube Studio.
- Niat unggah harus disimpan secara tahan lama sebelum unggah.
- Jika proses sebelumnya terputus, cari video menggunakan ref.
- Jika ref tidak ditemukan, jangan unggah ulang otomatis.
- Jika ref ditemukan lebih dari sekali, hentikan proses.
- Kondisi yang tidak pasti harus dihentikan untuk rekonsiliasi manual.
- Manifes dengan youtube_id hanya dilewati jika status akhirnya konsisten.
- Mode simulasi tidak menghubungi YouTube dan tidak mengubah manifes.
"""

import hashlib
import hmac
import json
import os
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .production import sha256_berkas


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
    """Memvalidasi catatan unggahan yang sudah selesai."""

    # Tidak ada youtube_id atau nilainya None:
    # manifes belum mencatat unggahan selesai.
    if "youtube_id" not in m or m.get("youtube_id") is None:
        return False

    yid = m.get("youtube_id")

    # ID kosong, hanya spasi, atau bukan string
    # merupakan catatan tidak valid, bukan unggahan baru.
    if not isinstance(yid, str) or not yid.strip():
        raise StatusPublikasiTidakSah(
            "youtube_id kosong atau tidak valid"
        )

    publikasi = m.get("publikasi")

    if not isinstance(publikasi, dict):
        raise StatusPublikasiTidakSah(
            "youtube_id tersedia tetapi catatan publikasi tidak ada"
        )

    ref = _ref_manifes(m)

    if publikasi.get("ref") != ref:
        raise StatusPublikasiTidakSah(
            "ref publikasi tidak cocok dengan ID manifes"
        )

    if publikasi.get("status") == "menunggu_pemrosesan":
        # ID sudah diketahui dan harus direkonsiliasi, bukan diunggah ulang.
        return False

    if publikasi.get("status") != "selesai":
        raise StatusPublikasiTidakSah(
            "youtube_id tersedia tetapi status publikasi bukan selesai/menunggu_pemrosesan"
        )

    return True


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
                f"- {_aman(s['lembaga'])}: {_aman(s['url'])}"
                for s in p["sumber_fakta"]
            )
        )

    bagian += [
        DISCLAIMER,
        _aman(p.get("credits", "")),
        f"(ref: {ref})",
    ]

    return "\n\n".join(bagian)


def _verifikasi_tanda_tangan_dashboard(m):
    """Verifikasi catatan persetujuan yang ditandatangani endpoint CEO."""
    a = m.get("approval") or {}
    secret = os.environ.get("CEO_APPROVAL_SIGNING_SECRET", "")
    if not secret or len(secret.encode("utf-8")) < 32:
        raise PersetujuanTidakSah(
            "secret tanda tangan persetujuan CEO belum dikonfigurasi"
        )
    event = {
        "content_id": m.get("id"),
        "decision": a.get("decision"),
        "decided_at": a.get("decided_at"),
        "decided_by": a.get("decided_by"),
        "file_id": a.get("file_id"),
        "manifest_file_id": a.get("manifest_file_id"),
        "method": a.get("method"),
        "sha256": a.get("sha256"),
    }
    if (
        a.get("method") != "dashboard"
        or a.get("decision") != "approved"
        or a.get("file_id") != (m.get("video") or {}).get("file_id")
        or a.get("manifest_file_id") != (m.get("manifest_drive") or {}).get("file_id")
        or a.get("sha256") != (m.get("video") or {}).get("sha256")
        or not isinstance(a.get("decided_by"), str)
        or not a.get("decided_by")
        or not isinstance(a.get("decided_at"), str)
        or not a.get("decided_at")
    ):
        raise PersetujuanTidakSah(
            "catatan persetujuan dashboard tidak cocok dengan paket"
        )
    payload = json.dumps(
        event,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    expected = hmac.new(
        secret.encode("utf-8"),
        payload,
        hashlib.sha256,
    ).hexdigest()
    supplied = str(a.get("signature") or "")
    if not hmac.compare_digest(expected, supplied):
        raise PersetujuanTidakSah(
            "tanda tangan persetujuan CEO tidak valid"
        )


def verifikasi_persetujuan(
    m,
    drive,
    cfg,
    workdir,
):
    """Verifikasi persetujuan Drive dan integritas berkas."""

    if m.get("status") != "approved" or m.get("stage") != "publisher":
        raise PersetujuanTidakSah(
            "manifes bukan status approved di tahap publisher"
        )

    v = m.get("video") or {}
    manifest_drive = m.get("manifest_drive") or {}
    manifest_file_id = manifest_drive.get("file_id")

    if not v.get("file_id") or not v.get("sha256") or not manifest_file_id:
        raise PersetujuanTidakSah(
            "referensi video, JSON pendamping, atau checksum tidak lengkap"
        )

    _verifikasi_tanda_tangan_dashboard(m)

    folder_disetujui = cfg.get("disetujui")
    if not folder_disetujui:
        raise PersetujuanTidakSah(
            "folder Disetujui tidak dikonfigurasi"
        )

    info = drive.info(v["file_id"])
    manifest_info = drive.info(manifest_file_id)
    if (
        info.get("trashed")
        or folder_disetujui not in (info.get("parents") or [])
        or info.get("name") != f"{m['id']}.mp4"
        or info.get("mimeType") not in (None, "video/mp4")
    ):
        raise PersetujuanTidakSah(
            "video tidak berada di folder Disetujui atau metadata tidak cocok"
        )
    if (
        manifest_info.get("trashed")
        or folder_disetujui not in (manifest_info.get("parents") or [])
        or manifest_info.get("name") != f"{m['id']}.json"
        or manifest_info.get("mimeType") not in (None, "application/json")
    ):
        raise PersetujuanTidakSah(
            "JSON pendamping tidak berada di folder Disetujui atau metadata tidak cocok"
        )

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
):
    """Memeriksa kelayakan unggah tanpa mengunggah atau menyimpan."""

    if _sudah_diunggah(m):
        return m, "sudah_memiliki_youtube_id"

    publikasi = m.get("publikasi") or {}
    status_sebelumnya = publikasi.get("status")

    if status_sebelumnya not in (None, "", "mengunggah", "menunggu_pemrosesan"):
        raise StatusPublikasiTidakSah(
            f"status publikasi tidak dapat diproses: "
            f"{status_sebelumnya}"
        )

    ref = _ref_manifes(m)

    if status_sebelumnya in ("mengunggah", "menunggu_pemrosesan"):
        if publikasi.get("ref") != ref:
            raise StatusPublikasiTidakSah(
                "ref pada status unggah/pemrosesan tidak cocok "
                "dengan ID manifes"
            )
        if status_sebelumnya == "menunggu_pemrosesan":
            yid = m.get("youtube_id")
            if not isinstance(yid, str) or not yid.strip():
                raise StatusPublikasiTidakSah(
                    "status menunggu_pemrosesan wajib memiliki youtube_id"
                )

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
    )

    try:
        return m, "siap_disimulasikan"

    finally:
        path.unlink(missing_ok=True)


def _verifikasi_video_private(
    yt,
    video_id,
    max_attempts=6,
    interval_seconds=10,
):
    """Verifikasi PRIVATE dengan polling terbatas.

    Mengembalikan None jika YouTube masih memproses setelah batas polling.
    Status gagal/tidak dikenal tetap fail-closed.
    """

    if not isinstance(video_id, str) or not video_id.strip():
        raise VerifikasiYouTubeGagal(
            "YouTube tidak memberikan ID video yang valid untuk diverifikasi."
        )

    for attempt in range(max_attempts):
        try:
            status = yt.status(video_id)
        except Exception as exc:
            raise VerifikasiYouTubeGagal(
                "Tidak dapat memverifikasi status video melalui YouTube."
            ) from exc

        if not isinstance(status, dict):
            raise VerifikasiYouTubeGagal(
                "YouTube tidak mengembalikan status video yang dapat diverifikasi."
            )

        privasi = status.get("privasi")
        unggah = status.get("unggah")
        pemrosesan = status.get("pemrosesan")

        if privasi != "private":
            raise VerifikasiYouTubeGagal(
                "Verifikasi ditolak: video tidak berstatus PRIVATE."
            )

        if unggah in ("failed", "rejected", "deleted") or pemrosesan in ("failed", "terminated"):
            raise VerifikasiYouTubeGagal(
                "Verifikasi ditolak: YouTube melaporkan kegagalan unggah/pemrosesan."
            )

        if unggah in ("uploaded", "processed") and pemrosesan == "succeeded":
            return status

        if unggah != "uploaded" or pemrosesan != "processing":
            raise VerifikasiYouTubeGagal(
                "Verifikasi ditolak: status unggah/pemrosesan YouTube tidak dikenal."
            )

        if attempt + 1 < max_attempts:
            time.sleep(interval_seconds)

    return None


def publikasikan(
    m,
    drive,
    yt,
    cfg,
    workdir,
    simpan,
    now=None,
    publish_at=None,
    kategori="26",
    untuk_anak=False,
):
    """Mengembalikan (manifes_baru, aksi)."""

    if publish_at:
        raise ValueError(
            "Penjadwalan publikasi otomatis dinonaktifkan. "
            "Unggahan otomatis selalu PRIVATE; persetujuan CEO dashboard tidak memublikasikan video."
        )

    now = now or _wib()

    if _sudah_diunggah(m):
        return m, "sudah"

    publikasi = m.get("publikasi") or {}
    status_sebelumnya = publikasi.get("status")

    if status_sebelumnya not in (None, "", "mengunggah", "menunggu_pemrosesan"):
        raise StatusPublikasiTidakSah(
            f"status publikasi tidak dapat diproses: "
            f"{status_sebelumnya}"
        )

    ref = _ref_manifes(m)

    if status_sebelumnya in ("mengunggah", "menunggu_pemrosesan"):
        if publikasi.get("ref") != ref:
            raise StatusPublikasiTidakSah(
                "ref pada status unggah/pemrosesan tidak cocok "
                "dengan ID manifes"
            )
        if status_sebelumnya == "menunggu_pemrosesan":
            saved_id = m.get("youtube_id")
            if not isinstance(saved_id, str) or not saved_id.strip():
                raise StatusPublikasiTidakSah(
                    "status menunggu_pemrosesan wajib memiliki youtube_id"
                )

    path = verifikasi_persetujuan(
        m,
        drive,
        cfg,
        workdir,
    )

    try:
        yid = None

        if status_sebelumnya == "menunggu_pemrosesan":
            # Gunakan ID yang telah disimpan; jangan mencari/mengunggah ulang.
            yid = m["youtube_id"]
            aksi = "dilanjutkan"
        elif status_sebelumnya == "mengunggah":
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
            niat = dict(
                m,
                publikasi={
                    "status": "mengunggah",
                    "ref": ref,
                    "mulai": now,
                },
            )

            simpan(niat)

            yid = yt.unggah(
                path,
                bangun_judul(m),
                bangun_deskripsi(m, ref),
                kategori=kategori,
                untuk_anak=untuk_anak,
            )

            if not isinstance(yid, str) or not yid.strip():
                raise RuntimeError(
                    "YouTube tidak mengembalikan ID video yang valid"
                )

            aksi = "diunggah"

        # Simpan ID segera setelah YouTube mengembalikannya. Jika proses
        # pemrosesan memerlukan waktu lebih lama, retry berikutnya memakai ID ini.
        menunggu = dict(
            m,
            youtube_id=yid,
            note="Video sudah diterima YouTube; verifikasi pemrosesan perlu dilanjutkan. Jangan unggah ulang.",
            updated_at=now,
            publikasi={
                "status": "menunggu_pemrosesan",
                "ref": ref,
                "mulai": publikasi.get("mulai", now),
            },
        )
        simpan(menunggu)

        status_akhir = _verifikasi_video_private(yt, yid)
        if status_akhir is None:
            pending = dict(
                menunggu,
                status="approved",
                note="Video sudah diterima YouTube dan masih diproses. Jalankan rekonsiliasi Publisher; jangan unggah ulang.",
                updated_at=now,
            )
            simpan(pending)
            return pending, "menunggu_pemrosesan"

        baru = dict(
            menunggu,
            status="scheduled",
            note="Video telah diunggah PRIVATE dan siap dipublikasikan manual oleh CEO melalui YouTube Studio",
            updated_at=now,
            publikasi={
                "status": "selesai",
                "ref": ref,
            },
        )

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

    if s.get("privasi") == "public" and s.get("pemrosesan") == "succeeded":
        return (
            dict(
                m,
                status="published",
                note="CEO telah memublikasikan video melalui YouTube Studio.",
                updated_at=now,
            ),
            "tayang",
        )

    if s.get("privasi") == "private" and s.get("pemrosesan") == "succeeded":
        return (
            dict(
                m,
                note="Video tetap PRIVATE dan siap dipublikasikan manual oleh CEO melalui YouTube Studio.",
                updated_at=now,
            ),
            "siap_dipublikasikan_manual",
        )

    if s.get("privasi") in ("private", "public") and s.get("pemrosesan") in (None, "processing"):
        return m, "belum_diproses"

    return (
        dict(
            m,
            status="error",
            note=(
                "Privasi atau pemrosesan video tidak sesuai kebijakan. "
                "Unggahan otomatis wajib PRIVATE; hanya perubahan manual CEO menjadi PUBLIC yang diterima."
            ),
            updated_at=now,
        ),
        "privasi_tidak_sah",
    )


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
        "--id",
        dest="content_id",
        help="Batasi Publisher pada satu ID konten yang telah disetujui CEO.",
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

    drive = (
        buat_drive_dari_env()
        if x.perintah in ("unggah", "simulasi")
        else None
    )

    yt = None

    if x.perintah in ("unggah", "sinkron"):
        from .youtube import YouTubeNyata, YouTubeOAuthRefreshError

        yt = YouTubeNyata(
            os.environ["YT_CLIENT_ID"],
            os.environ["YT_CLIENT_SECRET"],
            os.environ["YT_REFRESH_TOKEN"],
            os.environ["YT_EXPECTED_CHANNEL_ID"],
        )

    kode = 0
    jumlah_diperiksa = 0
    jumlah_siap = 0
    jumlah_dilewati = 0
    jumlah_sudah = 0

    daftar_manifes = list(muat_manifes(x.manifests))
    if x.content_id:
        daftar_manifes = [
            (p, m) for p, m in daftar_manifes
            if m.get("id") == x.content_id
        ]
        if len(daftar_manifes) != 1:
            print("ID konten tidak ditemukan atau tidak unik.", file=sys.stderr)
            return 1

    with tempfile.TemporaryDirectory() as d:
        for p, m in daftar_manifes:

            def simpan(baru, p=p):
                simpan_manifes(p, baru)

                if x.setelah_simpan:
                    subprocess.run(
                        shlex.split(x.setelah_simpan),
                        check=True,
                    )

            try:
                if x.perintah == "simulasi":

                    # Kenali unggahan yang sudah selesai
                    # sebelum memeriksa status approved.
                    if _sudah_diunggah(m):
                        jumlah_sudah += 1
                        print(
                            f"{m['id']}: SUDAH - video telah "
                            "diunggah sebelumnya. Tidak diunggah ulang."
                        )
                        continue

                    if m.get("status") != "approved":
                        jumlah_dilewati += 1
                        continue

                    jumlah_diperiksa += 1

                    _, aksi = simulasikan(
                        m,
                        drive,
                        cfg,
                        d,
                    )

                    if aksi == "siap_disimulasikan":
                        jumlah_siap += 1
                        print(
                            f"{m['id']}: SIAP - lolos pemeriksaan. "
                            "Tidak ada unggahan."
                        )
                    elif aksi == "sudah_memiliki_youtube_id":
                        jumlah_sudah += 1
                        print(
                            f"{m['id']}: SUDAH - video telah "
                            "diunggah sebelumnya."
                        )
                    else:
                        jumlah_dilewati += 1
                        print(
                            f"{m['id']}: {aksi}",
                            file=sys.stderr,
                        )

                elif x.perintah == "unggah":

                    # Validasi konsistensi catatan unggahan
                    # sebelum memutuskan melewati manifes.
                    if _sudah_diunggah(m):
                        print(
                            f"{m['id']}: sudah - tidak diunggah ulang"
                        )
                        continue

                    if m.get("status") != "approved":
                        continue

                    _, aksi = publikasikan(
                        m,
                        drive,
                        yt,
                        cfg,
                        d,
                        simpan,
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

                kode = 2
                break

            except (
                PersetujuanTidakSah,
                StatusPublikasiTidakSah,
                VerifikasiYouTubeGagal,
            ) as e:
                print(
                    f"{m['id']}: DITOLAK: {e}",
                    file=sys.stderr,
                )

                kode = 1
                break

            except YouTubeOAuthRefreshError as e:
                print(
                    f"{m['id']}: OAUTH_REFRESH_GAGAL "
                    f"kode={e.code}; {e}",
                    file=sys.stderr,
                )

                kode = 1
                break

            except Exception as e:
                print(
                    f"{m['id']}: GALAT {type(e).__name__}",
                    file=sys.stderr,
                )

                kode = 1
                break

    if x.perintah == "simulasi":
        print()
        print("========== HASIL SIMULASI PUBLISHER ==========")
        print(f"Manifes approved diperiksa : {jumlah_diperiksa}")
        print(f"Video lolos pemeriksaan    : {jumlah_siap}")
        print(f"Video sudah diunggah       : {jumlah_sudah}")
        print(f"Manifes dilewati           : {jumlah_dilewati}")
        print("Unggahan YouTube           : TIDAK DILAKUKAN")
        print("Perubahan manifes           : TIDAK DILAKUKAN")
        print("==============================================")

    return kode


if __name__ == "__main__":
    raise SystemExit(main())
