"""Adapter Google Drive melalui Google Apps Script bridge.

GitHub Actions tidak menyimpan OAuth token Google. Apps Script berjalan sebagai pemilik
Drive dan hanya mengekspos operasi terbatas: upload ke Menunggu-Review, baca metadata,
unduh berpotongan, dan hapus file uji berawalan __drive-test-.
"""
import base64
import hashlib
import json
import os
import time
import uuid
from pathlib import Path

import requests


class DriveBridgeError(RuntimeError):
    pass


class DriveAppsScript:
    def __init__(self, url=None, secret=None, timeout=60):
        self.url = (url or os.environ.get("DRIVE_BRIDGE_URL", "")).strip()
        self.secret = secret or os.environ.get("DRIVE_BRIDGE_SECRET", "")
        self.timeout = timeout
        if not self.url or not self.secret:
            raise DriveBridgeError("DRIVE_BRIDGE_URL dan DRIVE_BRIDGE_SECRET harus diatur")
        if not self.url.startswith("https://script.google.com/"):
            raise DriveBridgeError("DRIVE_BRIDGE_URL harus berupa URL HTTPS Google Apps Script")

    def _call(self, action, **params):
        payload = json.dumps({"action": action, **params}, ensure_ascii=False,
                             sort_keys=True, separators=(",", ":"))
        timestamp = str(int(time.time()))
        print(
            "[DRIVE-BRIDGE-DIAG] secret_sha256_prefix="
            + hashlib.sha256(self.secret.encode("utf-8")).hexdigest()[:12]
        )
        nonce = uuid.uuid4().hex
        message = f"{timestamp}\n{nonce}\n{payload}".encode("utf-8")
        import hmac
        sig = hmac.new(self.secret.encode("utf-8"), message, hashlib.sha256).hexdigest()
        envelope = {"timestamp": timestamp, "nonce": nonce,
                    "payload": payload, "signature": sig}
        try:
            response = requests.post(self.url, json=envelope, timeout=self.timeout)
            response.raise_for_status()
            data = response.json()
        except Exception as exc:
            raise DriveBridgeError(f"Apps Script bridge tidak merespons dengan benar: {type(exc).__name__}") from exc
        if not isinstance(data, dict) or not data.get("ok"):
            message = data.get("error", "respons bridge tidak valid") if isinstance(data, dict) else "respons bridge bukan JSON"
            raise DriveBridgeError(str(message))
        return data.get("result", {})

    def health(self):
        return self._call("health")

    def folder_info(self, folder_id):
        return self._call("folder_info", folder_id=folder_id)

    def unggah(self, path, folder_id, nama, deskripsi=""):
        path = Path(path)
        mime = "video/mp4" if path.suffix.lower() == ".mp4" else "application/octet-stream"
        size = path.stat().st_size
        if size <= 0:
            raise DriveBridgeError("Berkas kosong tidak dapat diunggah")
        session = self._call("create_upload", folder_id=folder_id, name=nama,
                             description=deskripsi, mime_type=mime, size=size)
        try:
            with path.open("rb") as f:
                response = requests.put(session["upload_url"], data=f,
                    headers={"Content-Length": str(size), "Content-Type": mime}, timeout=(30, 900))
            response.raise_for_status()
            result = response.json()
        except Exception as exc:
            raise DriveBridgeError(f"Upload resumable gagal: {type(exc).__name__}") from exc
        return {"id": result["id"], "md5": result.get("md5Checksum")}

    def info(self, file_id):
        return self._call("file_info", file_id=file_id)

    def unduh(self, file_id, path):
        info = self.info(file_id)
        size = int(info.get("size", 0))
        if size <= 0:
            raise DriveBridgeError("Ukuran berkas Drive tidak valid")
        chunk_size = 256 * 1024
        path = Path(path)
        with path.open("wb") as out:
            offset = 0
            while offset < size:
                result = self._call("download_chunk", file_id=file_id,
                                    start=offset, length=min(chunk_size, size-offset))
                chunk = base64.b64decode(result["data_b64"], validate=True)
                if not chunk:
                    raise DriveBridgeError("Drive mengembalikan potongan unduhan kosong")
                out.write(chunk)
                offset += len(chunk)
        if path.stat().st_size != size:
            path.unlink(missing_ok=True)
            raise DriveBridgeError("Ukuran hasil unduhan tidak cocok")

    def folder_bisa_ditulis(self, folder_id):
        # Ini mengukur kemampuan API bridge, bukan hak pemilik Gmail di Drive.
        # Bridge memang tidak menyediakan operasi tulis ke folder keputusan.
        self.folder_info(folder_id)  # pastikan folder terdaftar dan dapat dibaca
        return False

    def hapus_file_uji(self, file_id):
        return self._call("delete_test_file", file_id=file_id)


def buat_drive_dari_env():
    """Factory untuk pipeline: hanya Apps Script bridge, tanpa Service Account JSON."""
    return DriveAppsScript()


class DriveNyata:
    """Adapter Service Account lama; dipertahankan hanya untuk kompatibilitas historis.

    Tidak digunakan oleh workflow satu-Gmail/My Drive. Service Account tidak mempunyai
    kuota My Drive pribadi; gunakan DriveAppsScript untuk implementasi baru.
    """
    def __init__(self, info_kredensial):
        from google.oauth2 import service_account
        from googleapiclient.discovery import build
        kred = service_account.Credentials.from_service_account_info(
            info_kredensial, scopes=["https://www.googleapis.com/auth/drive"])
        self.s = build("drive", "v3", credentials=kred, cache_discovery=False)

    def unggah(self, path, folder_id, nama, deskripsi=""):
        from googleapiclient.http import MediaFileUpload
        media = MediaFileUpload(str(path), mimetype="video/mp4", resumable=True)
        r = self.s.files().create(body={"name": nama, "parents": [folder_id], "description": deskripsi},
                                  media_body=media, fields="id,md5Checksum", supportsAllDrives=True).execute()
        return {"id": r["id"], "md5": r.get("md5Checksum")}

    def info(self, file_id):
        return self.s.files().get(fileId=file_id, supportsAllDrives=True,
                                  fields="id,name,parents,description,md5Checksum,trashed,size").execute()

    def unduh(self, file_id, path):
        from googleapiclient.http import MediaIoBaseDownload
        with open(path, "wb") as f:
            dl = MediaIoBaseDownload(f, self.s.files().get_media(fileId=file_id, supportsAllDrives=True))
            done = False
            while not done:
                _, done = dl.next_chunk()

    def folder_bisa_ditulis(self, folder_id):
        r = self.s.files().get(fileId=folder_id, fields="capabilities(canAddChildren)", supportsAllDrives=True).execute()
        return bool((r.get("capabilities") or {}).get("canAddChildren"))
