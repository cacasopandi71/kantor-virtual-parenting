
"""Uji langsung Google Drive Apps Script Bridge.

Alur:
1. Memeriksa koneksi Bridge.
2. Memeriksa folder Menunggu-Review.
3. Mengunggah berkas uji kecil.
4. Membaca metadata berkas.
5. Mengunduh berkas.
6. Membandingkan SHA-256.
7. Menghapus berkas uji.

Tidak menyentuh video produksi dan tidak mengakses YouTube.
"""

import hashlib
import json
import sys
import tempfile
import uuid
from pathlib import Path


# Pastikan root repositori tersedia di jalur pencarian Python.
ROOT = Path(__file__).resolve().parent.parent

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


from pipeline.drive import (
    DriveAppsScript,
    DriveBridgeError,
)


CONFIG_PATH = ROOT / "config" / "drive.json"


def baca_folder_menunggu():
    """Membaca ID folder Menunggu-Review dari konfigurasi."""

    if not CONFIG_PATH.is_file():
        raise RuntimeError(
            f"Konfigurasi tidak ditemukan: {CONFIG_PATH}"
        )

    try:
        with CONFIG_PATH.open("r", encoding="utf-8") as file:
            config = json.load(file)
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(
            "config/drive.json tidak dapat dibaca sebagai JSON valid"
        ) from exc

    folder_id = config.get("menunggu")

    if not isinstance(folder_id, str) or not folder_id.strip():
        raise RuntimeError(
            "ID folder 'menunggu' tidak ditemukan di config/drive.json"
        )

    return folder_id.strip()


def sha256_file(path):
    """Menghitung SHA-256 berkas."""

    digest = hashlib.sha256()

    with Path(path).open("rb") as file:
        for bagian in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(bagian)

    return digest.hexdigest()


def main():
    drive = None
    file_id = None
    nama_file = f"__drive-test-{uuid.uuid4().hex}.txt"
    hasil = 1

    print("=" * 60)
    print("UJI LANGSUNG GOOGLE DRIVE APPS SCRIPT BRIDGE")
    print("=" * 60)

    try:
        folder_id = baca_folder_menunggu()

        print("\n[1/6] Membuat koneksi Drive Bridge...")

        drive = DriveAppsScript()

        print("Koneksi adapter berhasil dibuat.")

        print("\n[2/6] Memeriksa kesehatan Apps Script Bridge...")

        health = drive.health()

        if not isinstance(health, dict):
            raise RuntimeError(
                "Respons health Bridge tidak valid"
            )

        print("Health check berhasil.")

        print("\n[3/6] Memeriksa folder Menunggu-Review...")

        drive.folder_info(folder_id)

        print("Folder tujuan berhasil diperiksa.")

        isi_asli = (
            "KANTOR VIRTUAL PARENTING v8.1\n"
            "LIVE DRIVE BRIDGE DOWNLOAD TEST\n"
            f"ID UJI: {uuid.uuid4().hex}\n"
            "Berkas ini hanya untuk pengujian koneksi.\n"
        ).encode("utf-8")

        with tempfile.TemporaryDirectory(
            prefix="kvp-drive-test-"
        ) as temporary:
            temporary = Path(temporary)

            sumber = temporary / nama_file
            hasil_unduhan = temporary / "hasil-unduhan.txt"

            sumber.write_bytes(isi_asli)

            checksum_asli = sha256_file(sumber)

            print("\n[4/6] Mengunggah berkas uji kecil...")

            upload = drive.unggah(
                path=sumber,
                folder_id=folder_id,
                nama=nama_file,
                deskripsi=(
                    "Berkas uji otomatis Drive Bridge v8.1. "
                    "Bukan video produksi."
                ),
            )

            file_id = upload.get("id")

            if not file_id:
                raise RuntimeError(
                    "Upload tidak menghasilkan ID berkas"
                )

            print("Upload berhasil.")
            print(f"Nama berkas: {nama_file}")
            print(f"ID berkas: {file_id}")

            print("\n[5/6] Memeriksa metadata dan mengunduh...")

            metadata = drive.info(file_id)

            try:
                ukuran_drive = int(metadata.get("size", 0))
            except (TypeError, ValueError) as exc:
                raise RuntimeError(
                    "Ukuran berkas pada metadata tidak valid"
                ) from exc

            if ukuran_drive != len(isi_asli):
                raise RuntimeError(
                    "Ukuran metadata tidak cocok dengan berkas uji"
                )

            drive.unduh(
                file_id=file_id,
                path=hasil_unduhan,
            )

            checksum_unduhan = sha256_file(hasil_unduhan)

            if checksum_asli != checksum_unduhan:
                raise RuntimeError(
                    "SHA-256 berkas hasil unduhan tidak cocok"
                )

            if hasil_unduhan.read_bytes() != isi_asli:
                raise RuntimeError(
                    "Isi berkas hasil unduhan tidak identik"
                )

            print("Unduhan berhasil.")
            print("Ukuran berkas cocok.")
            print("SHA-256 cocok.")
            print("Isi berkas identik.")

        hasil = 0

    except (DriveBridgeError, RuntimeError, OSError) as exc:
        print("\nPENGUJIAN GAGAL:")
        print(f"{type(exc).__name__}: {exc}")

    finally:
        if drive is not None and file_id:
            print("\n[6/6] Menghapus berkas uji dari Drive...")

            try:
                drive.hapus_file_uji(file_id)

                print(
                    "Permintaan penghapusan berkas uji "
                    "berhasil diterima oleh Bridge."
                )

            except Exception as exc:
                print(
                    "PERINGATAN: Berkas uji belum dapat "
                    "dipastikan terhapus."
                )
                print(f"{type(exc).__name__}: {exc}")
                hasil = 1

        elif file_id is None:
            print(
                "\nTidak ada berkas uji yang berhasil dibuat; "
                "tidak ada berkas yang perlu dihapus."
            )

    print("\n" + "=" * 60)

    if hasil == 0:
        print("HASIL: UJI LANGSUNG DRIVE BRIDGE BERHASIL")
    else:
        print("HASIL: UJI LANGSUNG DRIVE BRIDGE GAGAL")

    print("=" * 60)

    return hasil


if __name__ == "__main__":
    sys.exit(main())
