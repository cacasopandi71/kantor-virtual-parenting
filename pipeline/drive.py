
"""Adapter Google Drive melalui Google Apps Script bridge.

GitHub Actions tidak menyimpan OAuth token Google. Apps Script berjalan sebagai pemilik
Drive dan hanya mengekspos operasi terbatas: upload ke Menunggu-Review, baca metadata,
unduh berpotongan, dan hapus file uji berawalan __drive-test-.

Keamanan:
- HMAC-SHA256 dengan timestamp dan nonce.
- Diagnosis fingerprint secret dan hash tanpa membuka secret.
- Upload hanya melalui operasi yang diizinkan Apps Script.

Dukungan MIME:
- MP4  : video/mp4
- JSON : application/json
- Lainnya: deteksi otomatis berdasarkan ekstensi.
"""

import base64
import hashlib
import hmac
import json
import mimetypes
import os
import time
import uuid
from pathlib import Path

import requests


class DriveBridgeError(RuntimeError):
    """Kesalahan komunikasi atau operasi Google Drive Bridge."""


def _mime_type_berkas(path):
    """Menentukan MIME type berdasarkan ekstensi berkas."""
    path = Path(path)
    ekstensi = path.suffix.lower()

    mime_khusus = {
        ".mp4": "video/mp4",
        ".json": "application/json",
    }

    if ekstensi in mime_khusus:
        return mime_khusus[ekstensi]

    mime, _ = mimetypes.guess_type(path.name)
    return mime or "application/octet-stream"


class DriveAppsScript:
    """Adapter Google Drive melalui Apps Script Bridge."""

    def __init__(self, url=None, secret=None, timeout=60):
        self.url = (url or os.environ.get("DRIVE_BRIDGE_URL", "")).strip()
        self.secret = secret or os.environ.get("DRIVE_BRIDGE_SECRET", "")
        self.timeout = timeout

        if not self.url or not self.secret:
            raise DriveBridgeError(
                "DRIVE_BRIDGE_URL dan DRIVE_BRIDGE_SECRET harus diatur"
            )

        if not self.url.startswith("https://script.google.com/"):
            raise DriveBridgeError(
                "DRIVE_BRIDGE_URL harus berupa URL HTTPS Google Apps Script"
            )

    def _call(self, action, **params):
        """Mengirim permintaan terautentikasi ke Apps Script Bridge."""

        payload = json.dumps(
            {"action": action, **params},
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )

        timestamp = str(int(time.time()))
        nonce = uuid.uuid4().hex

        secret_bytes = self.secret.encode("utf-8")
        payload_bytes = payload.encode("utf-8")

        message = (
            f"{timestamp}\n{nonce}\n{payload}"
        ).encode("utf-8")

        signature = hmac.new(
            secret_bytes,
            message,
            hashlib.sha256,
        ).hexdigest()

        # Diagnosis aman. Tidak mencetak secret, payload, nonce,
        # ataupun signature secara lengkap.
        print(
            "[DRIVE-BRIDGE-DIAG] secret_sha256_prefix="
            + hashlib.sha256(secret_bytes).hexdigest()[:12]
        )
        print(
            "[DRIVE-BRIDGE-DIAG] payload_sha256="
            + hashlib.sha256(payload_bytes).hexdigest()
        )
        print(
            "[DRIVE-BRIDGE-DIAG] message_sha256="
            + hashlib.sha256(message).hexdigest()
        )
        print(
            "[DRIVE-BRIDGE-DIAG] signature_prefix="
            + signature[:12]
        )

        envelope = {
            "timestamp": timestamp,
            "nonce": nonce,
            "payload": payload,
            "signature": signature,
        }

        try:
            response = requests.post(
                self.url,
                json=envelope,
                timeout=self.timeout,
            )
            response.raise_for_status()
            data = response.json()

        except requests.exceptions.Timeout as exc:
            raise DriveBridgeError(
                "Waktu tunggu Apps Script Bridge habis"
            ) from exc

        except requests.exceptions.HTTPError as exc:
            status = (
                exc.response.status_code
                if exc.response is not None
                else "tidak diketahui"
            )
            raise DriveBridgeError(
                f"HTTP error dari Apps Script Bridge: {status}"
            ) from exc

        except requests.exceptions.RequestException as exc:
            raise DriveBridgeError(
                f"Koneksi Apps Script Bridge gagal: {type(exc).__name__}"
            ) from exc

        except ValueError as exc:
            raise DriveBridgeError(
                "Apps Script Bridge mengembalikan respons bukan JSON"
            ) from exc

        if not isinstance(data, dict):
            raise DriveBridgeError(
                "Respons Apps Script Bridge bukan objek JSON"
            )

        if not data.get("ok"):
            error = data.get("error", "Respons bridge tidak valid")

            if str(error) == "Signature tidak valid":
                raise DriveBridgeError(
                    "Signature tidak valid. Periksa log DRIVE-BRIDGE-DIAG "
                    "di GitHub Actions dan Apps Script."
                )

            raise DriveBridgeError(str(error))

        result = data.get("result", {})

        if not isinstance(result, dict):
            raise DriveBridgeError(
                "Bagian result dari Bridge bukan objek JSON"
            )

        return result

    def health(self):
        return self._call("health")

    def folder_info(self, folder_id):
        return self._call("folder_info", folder_id=folder_id)

    def unggah(self, path, folder_id, nama, deskripsi=""):
        """Mengunggah berkas ke folder yang diizinkan Apps Script."""

        path = Path(path)

        if not path.is_file():
            raise DriveBridgeError(
                f"Berkas yang akan diunggah tidak ditemukan: {path}"
            )

        mime = _mime_type_berkas(path)
        size = path.stat().st_size

        if size <= 0:
            raise DriveBridgeError(
                "Berkas kosong tidak dapat diunggah"
            )

        print(
            f"[DRIVE-UPLOAD] nama={nama} mime={mime} ukuran={size}"
        )

        session = self._call(
            "create_upload",
            folder_id=folder_id,
            name=nama,
            description=deskripsi,
            mime_type=mime,
            size=size,
        )

        upload_url = session.get("upload_url")

        if not isinstance(upload_url, str) or not upload_url.startswith("https://"):
            raise DriveBridgeError(
                "Bridge tidak mengembalikan upload session URL HTTPS yang valid"
            )

        try:
            with path.open("rb") as file_obj:
                response = requests.put(
                    upload_url,
                    data=file_obj,
                    headers={
                        "Content-Length": str(size),
                        "Content-Type": mime,
                    },
                    timeout=(30, 900),
                )

            response.raise_for_status()
            result = response.json()

        except requests.exceptions.Timeout as exc:
            raise DriveBridgeError(
                "Waktu tunggu upload Google Drive habis"
            ) from exc

        except requests.exceptions.HTTPError as exc:
            status = (
                exc.response.status_code
                if exc.response is not None
                else "tidak diketahui"
            )
            raise DriveBridgeError(
                f"HTTP error saat upload Google Drive: {status}"
            ) from exc

        except requests.exceptions.RequestException as exc:
            raise DriveBridgeError(
                f"Upload resumable gagal: {type(exc).__name__}"
            ) from exc

        except ValueError as exc:
            raise DriveBridgeError(
                "Respons upload Drive bukan JSON"
            ) from exc

        if not isinstance(result, dict) or not result.get("id"):
            raise DriveBridgeError(
                "Google Drive tidak mengembalikan ID file setelah upload"
            )

        return {
            "id": result["id"],
            "md5": result.get("md5Checksum"),
        }

    def info(self, file_id):
        return self._call(
            "file_info",
            file_id=file_id,
        )

    def unduh(self, file_id, path):
        """Mengunduh berkas Drive dalam potongan 256 KB."""

        info = self.info(file_id)

        try:
            size = int(info.get("size", 0))
        except (TypeError, ValueError) as exc:
            raise DriveBridgeError(
                "Ukuran berkas Drive tidak valid"
            ) from exc

        if size <= 0:
            raise DriveBridgeError(
                "Ukuran berkas Drive tidak valid"
            )

        chunk_size = 256 * 1024
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)

        try:
            with path.open("wb") as output:
                offset = 0

                while offset < size:
                    panjang = min(chunk_size, size - offset)

                    result = self._call(
                        "download_chunk",
                        file_id=file_id,
                        start=offset,
                        length=panjang,
                    )

                    encoded = result.get("data_b64")

                    if not isinstance(encoded, str):
                        raise DriveBridgeError(
                            "Bridge tidak mengembalikan data unduhan Base64"
                        )

                    try:
                        chunk = base64.b64decode(
                            encoded,
                            validate=True,
                        )
                    except (ValueError, TypeError) as exc:
                        raise DriveBridgeError(
                            "Data unduhan Base64 tidak valid"
                        ) from exc

                    if not chunk:
                        raise DriveBridgeError(
                            "Drive mengembalikan potongan unduhan kosong"
                        )

                    if len(chunk) > panjang:
                        raise DriveBridgeError(
                            "Potongan unduhan melebihi panjang yang diminta"
                        )

                    output.write(chunk)
                    offset += len(chunk)

            if path.stat().st_size != size:
                raise DriveBridgeError(
                    "Ukuran hasil unduhan tidak cocok"
                )

        except Exception:
            path.unlink(missing_ok=True)
            raise

    def folder_bisa_ditulis(self, folder_id):
        """Bridge tidak menyediakan operasi tulis ke folder keputusan."""

        self.folder_info(folder_id)
        return False

    def hapus_file_uji(self, file_id):
        return self._call(
            "delete_test_file",
            file_id=file_id,
        )


def buat_drive_dari_env():
    """Factory pipeline: Apps Script Bridge tanpa Service Account JSON."""
    return DriveAppsScript()


class DriveNyata:
    """Adapter Service Account lama untuk kompatibilitas historis.

    Tidak digunakan oleh workflow satu-Gmail/My Drive.
    Implementasi aktif menggunakan DriveAppsScript.
    """

    def __init__(self, info_kredensial):
        from google.oauth2 import service_account
        from googleapiclient.discovery import build

        credentials = service_account.Credentials.from_service_account_info(
            info_kredensial,
            scopes=["https://www.googleapis.com/auth/drive"],
        )

        self.s = build(
            "drive",
            "v3",
            credentials=credentials,
            cache_discovery=False,
        )

    def unggah(self, path, folder_id, nama, deskripsi=""):
        from googleapiclient.http import MediaFileUpload

        path = Path(path)

        if not path.is_file():
            raise DriveBridgeError(
                f"Berkas yang akan diunggah tidak ditemukan: {path}"
            )

        mime = _mime_type_berkas(path)

        media = MediaFileUpload(
            str(path),
            mimetype=mime,
            resumable=True,
        )

        result = self.s.files().create(
            body={
                "name": nama,
                "parents": [folder_id],
                "description": deskripsi,
            },
            media_body=media,
            fields="id,md5Checksum",
            supportsAllDrives=True,
        ).execute()

        return {
            "id": result["id"],
            "md5": result.get("md5Checksum"),
        }

    def info(self, file_id):
        return self.s.files().get(
            fileId=file_id,
            supportsAllDrives=True,
            fields="id,name,parents,description,md5Checksum,trashed,size",
        ).execute()

    def unduh(self, file_id, path):
        from googleapiclient.http import MediaIoBaseDownload

        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)

        with path.open("wb") as output:
            downloader = MediaIoBaseDownload(
                output,
                self.s.files().get_media(
                    fileId=file_id,
                    supportsAllDrives=True,
                ),
            )

            done = False

            while not done:
                _, done = downloader.next_chunk()

    def folder_bisa_ditulis(self, folder_id):
        result = self.s.files().get(
            fileId=folder_id,
            fields="capabilities(canAddChildren)",
            supportsAllDrives=True,
        ).execute()

        return bool(
            (result.get("capabilities") or {}).get("canAddChildren")
        )
