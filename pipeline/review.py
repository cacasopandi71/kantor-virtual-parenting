
"""Alur review: kirim video dan manifest ke Menunggu-Review,
lalu baca keputusan pemilik dari folder.

Model keamanan:
- Pemilik menyetujui dengan MEMINDAHKAN berkas video ke folder
  Disetujui (atau Ditolak) di Drive.
- Robot hanya boleh MEMBACA folder Disetujui dan Ditolak.
- Keputusan ditolak jika adapter melaporkan kemampuan menulis ke
  folder keputusan, kecuali izin_longgar diaktifkan secara eksplisit.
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
    """Menghitung MD5 berkas untuk pemeriksaan integritas transfer."""
    h = hashlib.md5(usedforsecurity=False)

    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)

    return h.hexdigest()


def _url_drive(file_id):
    return f"https://drive.google.com/file/d/{file_id}/view"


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

        if not isinstance(hasil, dict) or not hasil.get("id"):
            raise SiapKirimGagal(
                "Drive tidak mengembalikan ID file manifest"
            )

        return {
            "file_id": hasil["id"],
            "url": _url_drive(hasil["id"])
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
    Gagal bila jejak produksi belum lengkap atau upload tidak tuntas.
    """

    masalah = periksa_produksi(
        dict(m, stage="arsip")
    )

    if masalah:
        raise SiapKirimGagal("; ".join(masalah))

    if not m.get("id"):
        raise SiapKirimGagal(
            "ID produksi tidak tersedia pada manifest"
        )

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

    if not isinstance(hasil_video, dict) or not hasil_video.get("id"):
        raise SiapKirimGagal(
            "Drive tidak mengembalikan ID file video"
        )

    if (
        hasil_video.get("md5")
        and hasil_video["md5"].lower() != md5.lower()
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
        url=_url_drive(hasil_video["id"]),
        video={
            "file_id": hasil_video["id"],
            "sha256": sha,
            "md5": md5
        }
    )

    # 3. Unggah manifest JSON pendamping.
    # File JSON berisi metadata produksi dan referensi video.
    # Referensi file manifest itu sendiri dicatat pada manifest lokal
    # setelah Drive mengembalikan ID unggahannya.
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


def _verifikasi_manifest_pendamping(m, drive, folder_menunggu, workdir):
    """Memastikan JSON di Drive adalah pasangan persis dari video yang direview."""
    referensi = m.get("manifest_drive") or {}
    manifest_id = referensi.get("file_id")
    video = m.get("video") or {}

    if (
        not isinstance(manifest_id, str)
        or not manifest_id.strip()
        or manifest_id == video.get("file_id")
    ):
        return False

    fd, nama_tmp = tempfile.mkstemp(
        dir=workdir,
        suffix=".review.json"
    )
    os.close(fd)
    path = Path(nama_tmp)

    try:
        info = drive.info(manifest_id)
        if (
            info.get("trashed")
            or info.get("name") != f"{m.get('id')}.json"
            or info.get("mimeType") not in (None, "application/json")
            or folder_menunggu not in (info.get("parents") or [])
        ):
            return False

        drive.unduh(manifest_id, path)
        data = json.loads(path.read_text(encoding="utf-8"))
        video_json = data.get("video") if isinstance(data, dict) else None

        return bool(
            isinstance(data, dict)
            and isinstance(video_json, dict)
            and data.get("id") == m.get("id")
            and data.get("stage") == "ceo"
            and data.get("status") == "waiting"
            and video_json.get("file_id") == video.get("file_id")
            and video_json.get("sha256") == video.get("sha256")
            and video_json.get("md5") == video.get("md5")
        )
    except (Exception):
        return False
    finally:
        path.unlink(missing_ok=True)


def _verifikasi_aktor_keputusan(drive, file_id, folder_asal, folder_tujuan):
    """Hanya menerima event MOVE terbaru jika dilakukan oleh CEO ke folder keputusan."""
    if not hasattr(drive, "approval_activity"):
        return False
    try:
        data = drive.approval_activity(file_id)
    except Exception:
        return False
    if not isinstance(data, dict) or data.get("bridge_owner_is_ceo") is not True:
        return False
    events = data.get("events")
    if not isinstance(events, list) or not events:
        return False

    terbaru = None
    waktu_terbaru = None
    for event in events:
        if not isinstance(event, dict):
            continue
        timestamp = event.get("timestamp")
        if not isinstance(timestamp, str) or not timestamp.strip():
            return False
        try:
            waktu = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
            if waktu.tzinfo is None:
                return False
        except ValueError:
            return False
        if waktu_terbaru is None or waktu > waktu_terbaru:
            terbaru = event
            waktu_terbaru = waktu

    return bool(
        terbaru
        and terbaru.get("actor_is_bridge_owner") is True
        and folder_tujuan in (terbaru.get("added_parents") or [])
        and folder_asal in (terbaru.get("removed_parents") or [])
    )


def _verifikasi_video(m, drive, info, workdir):
    """
    Memeriksa integritas video di Drive menggunakan:
    - SHA-256 dari hasil unduhan.
    - MD5 dari metadata Drive jika tersedia.

    Mengembalikan True jika cocok, False jika berubah.
    """

    v = m["video"]

    md5_drive = info.get("md5Checksum")

    # Pemeriksaan MD5 metadata Drive.
    if (
        md5_drive
        and v.get("md5")
        and md5_drive.lower() != v["md5"].lower()
    ):
        return False

    # Pemeriksaan SHA-256 dengan mengunduh ulang video.
    tmp = Path(workdir) / f"{m['id']}.cek"

    try:
        drive.unduh(v["file_id"], tmp)
        sha = sha256_berkas(tmp)

        if sha != v["sha256"]:
            return False

        # Periksa MD5 hasil unduhan jika checksum tersedia.
        if v.get("md5"):
            md5 = md5_berkas(tmp)

            if md5.lower() != v["md5"].lower():
                return False

        return True

    finally:
        tmp.unlink(missing_ok=True)


def rekonsiliasi(
    m,
    drive,
    cfg,
    workdir,
    now=None,
    izin_longgar=False
):
    """Membaca posisi video di Drive dan memverifikasi integritasnya."""

    if (
        m.get("status") != "waiting"
        or m.get("stage") != "ceo"
    ):
        return m, "lewati"

    now = now or _wib()
    v = m.get("video") or {}

    if not v.get("file_id") or not v.get("sha256"):
        return (
            _galat(
                m,
                "Referensi atau checksum video tidak lengkap",
                now
            ),
            "error"
        )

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

        if not _verifikasi_manifest_pendamping(m, drive, cfg["menunggu"], workdir):
            return (
                _galat(m, "Manifest JSON pendamping tidak cocok atau tidak dapat diverifikasi", now),
                "manifest_tidak_sah",
            )

        if not _verifikasi_aktor_keputusan(drive, v["file_id"], cfg["menunggu"], cfg["disetujui"]):
            return (
                _galat(m, "Aktivitas pemindahan ke Disetujui tidak dapat diverifikasi sebagai tindakan CEO", now),
                "aktor_tidak_sah",
            )

        if not _verifikasi_video(m, drive, info, workdir):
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

        if not _verifikasi_manifest_pendamping(m, drive, cfg["menunggu"], workdir):
            return (
                _galat(m, "Manifest JSON pendamping tidak cocok atau tidak dapat diverifikasi", now),
                "manifest_tidak_sah",
            )

        if not _verifikasi_aktor_keputusan(drive, v["file_id"], cfg["menunggu"], cfg["ditolak"]):
            return (
                _galat(m, "Aktivitas pemindahan ke Ditolak tidak dapat diverifikasi sebagai tindakan CEO", now),
                "aktor_tidak_sah",
            )

        if not _verifikasi_video(m, drive, info, workdir):
            return (
                _galat(
                    m,
                    "Berkas berubah setelah dikirim; "
                    "penolakan tidak dapat diverifikasi",
                    now
                ),
                "berubah"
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
    path.parent.mkdir(parents=True, exist_ok=True)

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
            f.flush()
            os.fsync(f.fileno())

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
                "Video: " + manifest_baru["url"]
            )

            print(
                "Manifest: "
                + manifest_baru["manifest_drive"]["url"]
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
