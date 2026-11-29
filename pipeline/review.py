
"""Alur review: kirim video dan manifest ke Menunggu-Review,
lalu baca keputusan pemilik dari folder.

Model keamanan:
- Pemilik menyetujui dengan MEMINDAHKAN berkas video ke folder
  Disetujui (atau Ditolak) di Drive.
- Robot hanya boleh MEMBACA folder Disetujui dan Ditolak.
- Sebelum menerima keputusan, robot memeriksa bahwa dirinya tidak
  bisa menulis ke folder keputusan; jika bisa, keputusan ditolak.
- Keputusan terikat pada checksum SHA-256 dan MD5 video.
- Waktu keputusan = waktu terdeteksi oleh robot.
- Manifest JSON diunggah sebagai berkas pendamping video.
"""

import hashlib
import json
import os
import tempfile

from datetime import datetime, timedelta, timezone
from pathlib import Path

from .production import periksa_produksi, sha256_berkas


class PintuTerbuka(Exception):
    """Robot bisa menulis ke folder keputusan."""


class SiapKirimGagal(Exception):
    """Produksi tidak memenuhi syarat untuk dikirim ke review."""


def _wib():
    return datetime.now(
        timezone(timedelta(hours=7))
    ).isoformat(timespec="seconds")


def md5_berkas(path):
    h = hashlib.md5(usedforsecurity=False)

    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)

    return h.hexdigest()


def _unggah_manifest(manifest, drive, folder_menunggu):
    """Membuat dan mengunggah manifest JSON pendamping video."""

    fd, nama_tmp = tempfile.mkstemp(suffix=".json")

    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(
                manifest,
                f,
                ensure_ascii=False,
                indent=2
            )
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())

        hasil = drive.unggah(
            nama_tmp,
            folder_menunggu,
            f"{manifest['id']}.json",
            f"Manifest produksi {manifest['id']}"
        )

        if not hasil.get("id"):
            raise SiapKirimGagal(
                "Drive tidak mengembalikan ID file manifest"
            )

        return {
            "file_id": hasil["id"],
            "url": (
                f"https://drive.google.com/file/d/"
                f"{hasil['id']}/view"
            )
        }

    except SiapKirimGagal:
        raise

    except Exception as e:
        raise SiapKirimGagal(
            f"Gagal mengunggah manifest JSON: {e}"
        ) from e

    finally:
        try:
            os.unlink(nama_tmp)
        except FileNotFoundError:
            pass


def antar_ke_review(
    m,
    video_path,
    drive,
    folder_menunggu,
    now=None
):
    """
    Mengembalikan manifest baru:
    stage ceo, status waiting.

    Mengunggah video dan manifest JSON pendamping.
    Gagal bila jejak produksi belum lengkap.
    """

    masalah = periksa_produksi(
        dict(m, stage="arsip")
    )

    if masalah:
        raise SiapKirimGagal("; ".join(masalah))

    video_path = Path(video_path)

    if not video_path.is_file():
        raise SiapKirimGagal(
            f"File video tidak ditemukan: {video_path}"
        )

    if video_path.stat().st_size <= 0:
        raise SiapKirimGagal(
            "File video kosong"
        )

    sha = sha256_berkas(video_path)
    md5 = md5_berkas(video_path)

    # 1. Unggah video.
    try:
        hasil_video = drive.unggah(
            video_path,
            folder_menunggu,
            f"{m['id']}.mp4",
            m.get("title", "")
        )

    except Exception as e:
        raise SiapKirimGagal(
            f"Gagal mengunggah video ke Drive: {e}"
        ) from e

    if not hasil_video.get("id"):
        raise SiapKirimGagal(
            "Drive tidak mengembalikan ID file video"
        )

    if (
        hasil_video.get("md5")
        and hasil_video["md5"] != md5
    ):
        raise SiapKirimGagal(
            "Checksum Drive tidak cocok dengan berkas lokal; "
            "unggahan video rusak"
        )

    waktu = now or _wib()

    # 2. Susun manifest review.
    manifest_baru = dict(
        m,
        stage="ceo",
        status="waiting",
        note="Menunggu persetujuan CEO",
        updated_at=waktu,
        url=(
            f"https://drive.google.com/file/d/"
            f"{hasil_video['id']}/view"
        ),
        video={
            "file_id": hasil_video["id"],
            "sha256": sha,
            "md5": md5
        }
    )

    # 3. Unggah manifest JSON sebagai file pendamping.
    # Referensi manifest_drive disimpan pada manifest lokal
    # setelah unggahan berhasil, agar tidak membuat referensi
    # file yang belum ada di Drive.
    referensi_manifest = _unggah_manifest(
        manifest_baru,
        drive,
        folder_menunggu
    )

    manifest_baru["manifest_drive"] = referensi_manifest

    return manifest_baru


def _pintu(drive, folder_id, izin_longgar):
    """
    True bila pintu longgar dan diizinkan.
    False bila ketat.
    Melempar PintuTerbuka bila longgar dan tidak diizinkan.
    """

    if drive.folder_bisa_ditulis(folder_id):
        if not izin_longgar:
            raise PintuTerbuka(
                f"Robot bisa menulis ke folder {folder_id}; "
                "jadikan robot hanya Pelihat di folder itu"
            )

        return True

    return False


def _galat(m, catatan, now):
    return dict(
        m,
        status="error",
        note=catatan,
        updated_at=now
    )


def rekonsiliasi(
    m,
    drive,
    cfg,
    workdir,
    now=None,
    izin_longgar=False
):
    """Membaca posisi berkas video di Drive."""

    if (
        m.get("status") != "waiting"
        or m.get("stage") != "ceo"
    ):
        return m, "lewati"

    now = now or _wib()
    v = m["video"]

    info = drive.info(v["file_id"])
    induk = set(info.get("parents") or [])

    if info.get("trashed"):
        return (
            _galat(m, "Berkas di tempat sampah Drive", now),
            "error"
        )

    if cfg["disetujui"] in induk:
        longgar = _pintu(
            drive,
            cfg["disetujui"],
            izin_longgar
        )

        tmp = Path(workdir) / f"{m['id']}.cek"

        drive.unduh(v["file_id"], tmp)

        try:
            sha = sha256_berkas(tmp)
        finally:
            tmp.unlink(missing_ok=True)

        md5_drive = info.get("md5Checksum")

        if (
            sha != v["sha256"]
            or (
                md5_drive
                and v.get("md5")
                and md5_drive != v["md5"]
            )
        ):
            return (
                _galat(
                    m,
                    "Berkas berubah setelah dikirim; "
                    "kirim ulang untuk review",
                    now
                ),
                "berubah"
            )

        appr = {
            "decision": "approved",
            "file_id": v["file_id"],
            "sha256": v["sha256"],
            "decided_at": now,
            "decided_by": cfg["pemilik"]
        }

        if longgar:
            appr["tingkat"] = "longgar"

        return (
            dict(
                m,
                stage="publisher",
                status="approved",
                note="Disetujui, menunggu unggah",
                updated_at=now,
                approval=appr
            ),
            "disetujui"
        )

    if cfg["ditolak"] in induk:
        longgar = _pintu(
            drive,
            cfg["ditolak"],
            izin_longgar
        )

        alasan = (
            (info.get("description") or "").strip()
            or "Dipindahkan ke folder Ditolak tanpa alasan tertulis"
        )

        appr = {
            "decision": "rejected",
            "file_id": v["file_id"],
            "sha256": v["sha256"],
            "decided_at": now,
            "decided_by": cfg["pemilik"],
            "reason": alasan
        }

        if longgar:
            appr["tingkat"] = "longgar"

        return (
            dict(
                m,
                stage="ceo",
                status="rejected",
                note="Ditolak",
                updated_at=now,
                approval=appr
            ),
            "ditolak"
        )

    if cfg["menunggu"] in induk:
        return m, "menunggu"

    return (
        _galat(
            m,
            "Berkas ada di folder yang tidak dikenal",
            now
        ),
        "error"
    )


def muat_manifes(folder):
    return [
        (p, json.loads(p.read_text(encoding="utf-8")))
        for p in sorted(Path(folder).glob("*.json"))
    ]


def simpan_manifes(path, m):
    path = Path(path)

    fd, tmp = tempfile.mkstemp(
        dir=path.parent,
        suffix=".tmp"
    )

    try:
        with os.fdopen(
            fd,
            "w",
            encoding="utf-8"
        ) as f:
            json.dump(
                m,
                f,
                ensure_ascii=False,
                indent=2
            )
            f.write("\n")

        os.replace(tmp, path)

    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def main(argv=None):
    import argparse
    import sys

    from .drive import buat_drive_dari_env

    ap = argparse.ArgumentParser(
        description="Alur review Drive"
    )

    sub = ap.add_subparsers(
        dest="cmd",
        required=True
    )

    a = sub.add_parser("antar")
    a.add_argument("manifes")
    a.add_argument("video")

    r = sub.add_parser("rekonsiliasi")
    r.add_argument("--manifests", required=True)

    r.add_argument(
        "--izin-longgar",
        action="store_true",
        help=(
            "terima keputusan walau robot bisa menulis "
            "(LEMAH)"
        )
    )

    for p in (a, r):
        p.add_argument(
            "--config",
            default="config/drive.json"
        )

    x = ap.parse_args(argv)

    cfg = json.loads(
        Path(x.config).read_text(encoding="utf-8")
    )

    drive = buat_drive_dari_env()

    try:
        if x.cmd == "antar":
            p = Path(x.manifes)

            manifest_awal = json.loads(
                p.read_text(encoding="utf-8")
            )

            manifest_baru = antar_ke_review(
                manifest_awal,
                x.video,
                drive,
                cfg["menunggu"]
            )

            simpan_manifes(
                p,
                manifest_baru
            )

            print(
                "OK: video dan manifest dikirim "
                "ke Menunggu-Review"
            )

            print(
                "Video: " +
                manifest_baru["url"]
            )

            print(
                "Manifest: " +
                manifest_baru["manifest_drive"]["url"]
            )

        else:
            with tempfile.TemporaryDirectory() as d:
                for p, m in muat_manifes(x.manifests):
                    baru, aksi = rekonsiliasi(
                        m,
                        drive,
                        cfg,
                        d,
                        izin_longgar=x.izin_longgar
                    )

                    if baru is not m:
                        simpan_manifes(p, baru)

                    print(f"{m['id']}: {aksi}")

    except (
        PintuTerbuka,
        SiapKirimGagal
    ) as e:
        print(
            f"GAGAL: {e}",
            file=sys.stderr
        )
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
