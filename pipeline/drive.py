
"""Adapter Google Drive melalui Google Apps Script bridge.

GitHub Actions tidak menyimpan OAuth token Google. Apps Script berjalan sebagai pemilik
Drive dan hanya mengekspos operasi terbatas: upload ke Menunggu-Review, baca metadata,
unduh berpotongan, dan hapus file uji berawalan __drive-test-.

Keamanan:
- HMAC-SHA256 dengan timestamp dan nonce.
- Setiap percobaan ulang menggunakan nonce dan signature baru.
- Upload hanya melalui operasi yang diizinkan Apps Script.
- Ukuran dan posisi setiap potongan unduhan diverifikasi.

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
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

import requests


class DriveBridgeError(RuntimeError):
    """Kesalahan komunikasi atau operasi Google Drive Bridge."""


def _valid_google_resumable_url(value):
    """Accept only Google's HTTPS Drive upload endpoint; session URLs are bearer credentials."""
    if not isinstance(value, str):
        return False
    try:
        parsed = urlsplit(value)
        return (
            parsed.scheme == "https"
            and parsed.hostname == "www.googleapis.com"
            and parsed.port in (None, 443)
            and parsed.username is None
            and parsed.password is None
            and not parsed.fragment
            and parsed.path.startswith("/upload/drive/")
        )
    except ValueError:
        return False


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

    def __init__(
        self,
        url=None,
        secret=None,
        timeout=60,
        download_timeout=120,
        download_retries=3,
    ):
        self.url = (
            url or os.environ.get("DRIVE_BRIDGE_URL", "")
        ).strip()

        self.secret = (
            secret or os.environ.get("DRIVE_BRIDGE_SECRET", "")
        )

        self.timeout = timeout
        self.download_timeout = download_timeout
        self.download_retries = download_retries

        if not self.url or not self.secret:
            raise DriveBridgeError(
                "DRIVE_BRIDGE_URL dan DRIVE_BRIDGE_SECRET harus diatur"
            )

        if not self.url.startswith("https://script.google.com/"):
            raise DriveBridgeError(
                "DRIVE_BRIDGE_URL harus berupa URL HTTPS Google Apps Script"
            )

        if self.timeout <= 0 or self.download_timeout <= 0:
            raise DriveBridgeError(
                "Timeout harus lebih besar dari nol"
            )

        if self.download_retries < 1:
            raise DriveBridgeError(
                "Jumlah percobaan unduhan minimal satu"
            )

    def _buat_envelope(self, action, params):
        """Membuat payload dan HMAC baru untuk setiap permintaan."""

        payload = json.dumps(
            {"action": action, **params},
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )

        timestamp = str(int(time.time()))
        nonce = uuid.uuid4().hex

        message = (
            f"{timestamp}\n{nonce}\n{payload}"
        ).encode("utf-8")

        signature = hmac.new(
            self.secret.encode("utf-8"),
            message,
            hashlib.sha256,
        ).hexdigest()

        return {
            "timestamp": timestamp,
            "nonce": nonce,
            "payload": payload,
            "signature": signature,
        }

    def _call(self, action, **params):
        """Mengirim permintaan terautentikasi ke Apps Script Bridge.

        Hanya download_chunk yang boleh dicoba ulang otomatis.
        Setiap percobaan menggunakan nonce dan HMAC baru.
        """

        is_download = action == "download_chunk"

        jumlah_percobaan = (
            self.download_retries if is_download else 1
        )

        timeout = (
            self.download_timeout if is_download else self.timeout
        )

        for percobaan in range(1, jumlah_percobaan + 1):
            envelope = self._buat_envelope(action, params)

            try:
                response = requests.post(
                    self.url,
                    json=envelope,
                    timeout=timeout,
                )

                response.raise_for_status()
                data = response.json()

            except requests.exceptions.Timeout as exc:
                if percobaan < jumlah_percobaan:
                    jeda = min(2 ** percobaan, 8)

                    print(
                        "[DRIVE-DOWNLOAD] Timeout pada potongan "
                        f"{params.get('start', '?')}; "
                        f"percobaan {percobaan}/{jumlah_percobaan}. "
                        f"Mencoba kembali dalam {jeda} detik."
                    )

                    time.sleep(jeda)
                    continue

                raise DriveBridgeError(
                    "Waktu tunggu Apps Script Bridge habis "
                    f"setelah {jumlah_percobaan} percobaan"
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
                    "Koneksi Apps Script Bridge gagal: "
                    f"{type(exc).__name__}"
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
                error = data.get(
                    "error",
                    "Respons bridge tidak valid",
                )

                if str(error) == "Signature tidak valid":
                    raise DriveBridgeError(
                        "Signature tidak valid. Periksa konfigurasi "
                        "DRIVE_BRIDGE_SECRET."
                    )

                raise DriveBridgeError(str(error))

            result = data.get("result", {})

            if not isinstance(result, dict):
                raise DriveBridgeError(
                    "Bagian result dari Bridge bukan objek JSON"
                )

            return result

        raise DriveBridgeError(
            "Permintaan Apps Script Bridge gagal"
        )

    def health(self):
        return self._call("health")

    def inspect_upload(self, idempotency_key):
        """Read-only inspection of one pending upload; never clears its reservation."""
        key = str(idempotency_key or "").lower()
        if len(key) != 64 or any(ch not in "0123456789abcdef" for ch in key):
            raise DriveBridgeError("Idempotency key harus berupa SHA-256 hex 64 karakter")
        return self._call("inspect_upload", idempotency_key=key)

    def resume_upload(self, idempotency_key):
        """Return a live resumable session only after Bridge positively probes it."""
        key = str(idempotency_key or "").lower()
        if len(key) != 64 or any(ch not in "0123456789abcdef" for ch in key):
            raise DriveBridgeError("Idempotency key harus berupa SHA-256 hex 64 karakter")
        result = self._call("resume_upload", idempotency_key=key)
        if result.get("status") != "active":
            raise DriveBridgeError("Bridge tidak mengonfirmasi sesi upload aktif")
        upload_url = result.get("upload_url")
        if not _valid_google_resumable_url(upload_url):
            raise DriveBridgeError("Bridge tidak mengembalikan upload session URL HTTPS yang valid")
        try:
            size = int(result.get("size"))
            offset = int(result.get("next_offset"))
        except (TypeError, ValueError) as exc:
            raise DriveBridgeError("Ukuran atau offset sesi upload tidak valid") from exc
        if size <= 0 or offset < 0 or offset >= size:
            raise DriveBridgeError("Offset sesi upload berada di luar rentang yang diizinkan")
        if result.get("idempotency_key") != key:
            raise DriveBridgeError("Identitas sesi upload tidak cocok")
        return result

    def folder_info(self, folder_id):
        return self._call(
            "folder_info",
            folder_id=folder_id,
        )

    def unggah(self, path, folder_id, nama, deskripsi="", guard=None):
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

        digest = hashlib.sha256()
        md5_digest = hashlib.md5(usedforsecurity=False)
        with path.open("rb") as source:
            for chunk in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(chunk)
                md5_digest.update(chunk)
        sha256 = digest.hexdigest()
        md5 = md5_digest.hexdigest()
        idempotency_key = hashlib.sha256(
            f"{folder_id}\\n{nama}\\n{sha256}".encode("utf-8")
        ).hexdigest()
        if guard is not None:
            guard.assert_active()
        try:
            session = self._call(
                "create_upload",
                folder_id=folder_id,
                name=nama,
                description=deskripsi,
                mime_type=mime,
                size=size,
                sha256=sha256,
                md5=md5,
                idempotency_key=idempotency_key,
            )
        except DriveBridgeError as exc:
            if "masih pending" in str(exc).casefold():
                # Re-running the normal upload entry point resumes the existing
                # reservation; it must never ask Bridge to create a second session.
                return self.resume_unggah(path, folder_id, nama, deskripsi, guard=guard)
            raise

        existing = session.get("existing_file")
        if existing is not None:
            if not isinstance(existing, dict) or not existing.get("id"):
                raise DriveBridgeError("Referensi file existing dari Bridge tidak valid")
            return {
                "id": existing["id"],
                "md5": existing.get("md5Checksum"),
                "reused": True,
            }

        upload_url = session.get("upload_url")

        if not _valid_google_resumable_url(upload_url):
            raise DriveBridgeError(
                "Bridge tidak mengembalikan upload session URL HTTPS yang valid"
            )

        if guard is not None:
            guard.assert_active()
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
                allow_redirects=False,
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

        if guard is not None:
            guard.assert_active()
        completed = self._call(
            "complete_upload",
            idempotency_key=idempotency_key,
            sha256=sha256,
            md5=md5,
            file_id=result["id"],
        )
        if completed.get("completed") is not True or completed.get("file_id") != result["id"]:
            raise DriveBridgeError("Bridge gagal mengonfirmasi penyelesaian upload idempoten")

        return {
            "id": result["id"],
            "md5": result.get("md5Checksum"),
            "reused": False,
        }

    def resume_unggah(self, path, folder_id, nama, deskripsi="", chunk_size=8 * 1024 * 1024, guard=None):
        """Resume an existing upload from Google's server-confirmed byte offset.

        This method never creates a replacement session. A timeout triggers a
        fresh Bridge probe; only the offset reported by Google is trusted.
        """
        path = Path(path)
        if not path.is_file():
            raise DriveBridgeError(f"Berkas yang akan diunggah tidak ditemukan: {path}")
        mime = _mime_type_berkas(path)
        size = path.stat().st_size
        if size <= 0:
            raise DriveBridgeError("Berkas kosong tidak dapat diunggah")
        if not isinstance(chunk_size, int) or chunk_size < 256 * 1024 or chunk_size % (256 * 1024):
            raise DriveBridgeError("Ukuran chunk harus kelipatan 256 KiB dan minimal 256 KiB")

        sha_digest = hashlib.sha256()
        md5_digest = hashlib.md5(usedforsecurity=False)
        with path.open("rb") as source:
            for data in iter(lambda: source.read(1024 * 1024), b""):
                sha_digest.update(data)
                md5_digest.update(data)
        sha256, md5 = sha_digest.hexdigest(), md5_digest.hexdigest()
        key = hashlib.sha256(f"{folder_id}\\n{nama}\\n{sha256}".encode("utf-8")).hexdigest()

        def verified_completed_file():
            inspected = self.inspect_upload(key)
            if inspected.get("status") != "verified_completed_pending":
                raise DriveBridgeError("Sesi tidak aktif dan tidak ada file selesai yang dapat diverifikasi")
            reservation = inspected.get("reservation") or {}
            if (reservation.get("name") != nama or reservation.get("mime_type") != mime or
                    int(reservation.get("size", -1)) != size or reservation.get("sha256") != sha256 or
                    reservation.get("md5") != md5):
                raise DriveBridgeError("Metadata file selesai tidak cocok dengan artefak lokal")
            matches = inspected.get("matching_files") or []
            if len(matches) != 1:
                raise DriveBridgeError("Jumlah file hasil rekonsiliasi tidak tunggal")
            item = matches[0]
            with tempfile.TemporaryDirectory(prefix="kvp-resume-verify-") as tmp:
                downloaded = Path(tmp) / "artifact.bin"
                self.unduh(item["id"], downloaded)
                actual_sha = hashlib.sha256(downloaded.read_bytes()).hexdigest()
                actual_md5 = hashlib.md5(downloaded.read_bytes(), usedforsecurity=False).hexdigest()
            if actual_sha != sha256 or actual_md5 != md5:
                raise DriveBridgeError("Checksum konten file Drive tidak cocok dengan artefak lokal")
            if guard is not None:
                guard.assert_active()
            receipt = self._call("complete_upload", idempotency_key=key,
                                 sha256=sha256, md5=md5, file_id=item["id"])
            if receipt.get("completed") is not True or receipt.get("file_id") != item["id"]:
                raise DriveBridgeError("Bridge gagal mengonfirmasi file hasil pemulihan")
            return {"id": item["id"], "md5": md5, "reused": True}

        try:
            session = self.resume_upload(key)
        except DriveBridgeError:
            # A final chunk may have completed at Google while its response was
            # lost. Reconcile the completed file before deciding this is blocked.
            return verified_completed_file()

        expected = {"name": nama, "mime_type": mime, "size": size,
                    "sha256": sha256, "md5": md5, "idempotency_key": key}
        for field, value in expected.items():
            if session.get(field) != value:
                raise DriveBridgeError(f"Metadata sesi tidak cocok: {field}")
        upload_url = session["upload_url"]
        offset = session["next_offset"]
        if offset < 0 or offset >= size:
            raise DriveBridgeError("Offset awal sesi tidak valid")
        no_progress_probes = 0

        while offset < size:
            end_exclusive = min(offset + chunk_size, size)
            with path.open("rb") as source:
                source.seek(offset)
                chunk = source.read(end_exclusive - offset)
            if len(chunk) != end_exclusive - offset:
                raise DriveBridgeError("Berkas lokal berubah saat proses resume")
            if guard is not None:
                guard.assert_active()
            try:
                response = requests.put(
                    upload_url, data=chunk,
                    headers={"Content-Length": str(len(chunk)), "Content-Type": mime,
                             "Content-Range": f"bytes {offset}-{end_exclusive - 1}/{size}"},
                    timeout=(30, 900),
                allow_redirects=False,
                )
            except requests.exceptions.RequestException:
                # Never guess progress after an ambiguous network outcome.
                try:
                    session = self.resume_upload(key)
                except DriveBridgeError:
                    return verified_completed_file()
                if any(session.get(field) != value for field, value in expected.items()):
                    raise DriveBridgeError("Metadata sesi berubah saat pemulihan")
                confirmed_offset = session["next_offset"]
                if confirmed_offset < offset:
                    raise DriveBridgeError("Offset sesi mundur; pemulihan dihentikan")
                if confirmed_offset == offset:
                    no_progress_probes += 1
                    if no_progress_probes >= 5:
                        raise DriveBridgeError("Tidak ada kemajuan upload setelah lima probe ulang")
                else:
                    no_progress_probes = 0
                upload_url, offset = session["upload_url"], confirmed_offset
                continue

            status = response.status_code
            if status in (200, 201):
                try:
                    result = response.json()
                except ValueError as exc:
                    raise DriveBridgeError("Respons upload Drive bukan JSON") from exc
                if not isinstance(result, dict) or not result.get("id"):
                    raise DriveBridgeError("Google Drive tidak mengembalikan ID file setelah upload")
                if guard is not None:
                    guard.assert_active()
                receipt = self._call("complete_upload", idempotency_key=key,
                                     sha256=sha256, md5=md5, file_id=result["id"])
                if receipt.get("completed") is not True or receipt.get("file_id") != result["id"]:
                    raise DriveBridgeError("Bridge gagal mengonfirmasi penyelesaian upload")
                return {"id": result["id"], "md5": result.get("md5Checksum"), "reused": False}
            if status != 308:
                if status in (404, 410):
                    raise DriveBridgeError("Sesi resumable kedaluwarsa; reservasi dipertahankan tanpa sesi pengganti")
                raise DriveBridgeError(f"HTTP error saat upload Google Drive: {status}")
            range_header = response.headers.get("Range", "")
            match = __import__("re").fullmatch(r"bytes=0-([0-9]+)", str(range_header))
            acknowledged = int(match.group(1)) + 1 if match else 0
            if acknowledged <= offset or acknowledged > size:
                raise DriveBridgeError("Offset acknowledgement Google tidak maju atau tidak valid")
            offset = acknowledged

        raise DriveBridgeError("Upload berhenti tanpa receipt final Google Drive")

    def list_folder(self, folder_id, page_size=1000):
        """Read-only, paginated metadata inventory for the configured Disetujui folder."""
        if not isinstance(folder_id, str) or not folder_id.strip():
            raise DriveBridgeError("ID folder wajib diisi")
        if not isinstance(page_size, int) or page_size < 1 or page_size > 1000:
            raise DriveBridgeError("page_size harus antara 1 dan 1000")
        files = []
        page_token = ""
        seen_tokens = set()
        while True:
            params = {"folder_id": folder_id, "page_size": page_size}
            if page_token:
                params["page_token"] = page_token
            result = self._call("list_folder", **params)
            if result.get("folder") != "Disetujui" or not isinstance(result.get("files"), list):
                raise DriveBridgeError("Respons inventaris folder tidak valid")
            for item in result["files"]:
                if not isinstance(item, dict) or not item.get("id") or not item.get("name"):
                    raise DriveBridgeError("Metadata file Drive tidak lengkap")
                if item.get("in_approved_folder") is not True or item.get("trashed") is True:
                    raise DriveBridgeError("Bridge mengembalikan file di luar folder Disetujui")
                files.append(item)
            next_token = result.get("next_page_token")
            if not next_token:
                break
            if next_token in seen_tokens:
                raise DriveBridgeError("Token pagination Drive berulang")
            seen_tokens.add(next_token)
            page_token = next_token
        return files

    def list_waiting_folder(self, folder_id, page_size=1000):
        """Read-only, paginated metadata inventory for Menunggu-Review."""
        if not isinstance(folder_id, str) or not folder_id.strip():
            raise DriveBridgeError("ID folder wajib diisi")
        if not isinstance(page_size, int) or page_size < 1 or page_size > 1000:
            raise DriveBridgeError("page_size harus antara 1 dan 1000")
        files = []
        page_token = ""
        seen_tokens = set()
        while True:
            params = {"folder_id": folder_id, "page_size": page_size}
            if page_token:
                params["page_token"] = page_token
            result = self._call("list_waiting_folder", **params)
            if result.get("folder") != "Menunggu-Review" or not isinstance(result.get("files"), list):
                raise DriveBridgeError("Respons inventaris folder sumber tidak valid")
            for item in result["files"]:
                if not isinstance(item, dict) or not item.get("id") or not item.get("name"):
                    raise DriveBridgeError("Metadata file Drive tidak lengkap")
                if item.get("in_waiting_folder") is not True or item.get("trashed") is True:
                    raise DriveBridgeError("Bridge mengembalikan file di luar folder Menunggu-Review")
                files.append(item)
            next_token = result.get("next_page_token")
            if not next_token:
                break
            if next_token in seen_tokens:
                raise DriveBridgeError("Token pagination Drive berulang")
            seen_tokens.add(next_token)
            page_token = next_token
        return files

    def info(self, file_id):
        return self._call(
            "file_info",
            file_id=file_id,
        )

    def approve_and_move_pair(
        self,
        content_id,
        video_file_id,
        manifest_file_id,
        sha256,
    ):
        """Memindahkan pasangan video/JSON setelah backend CEO memvalidasi persetujuan.

        Identitas CEO tidak diterima dari klien Drive; hanya backend tepercaya
        yang memiliki secret HMAC boleh memanggil operasi Bridge ini.
        """
        return self._call(
            "approve_and_move_pair",
            content_id=content_id,
            video_file_id=video_file_id,
            manifest_file_id=manifest_file_id,
            sha256=sha256,
        )

    def unduh(self, file_id, path):
        """Mengunduh berkas Drive dalam potongan 512 KB.

        Setiap potongan diverifikasi berdasarkan posisi dan panjang.
        Timeout sementara dicoba ulang oleh _call().
        """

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

        chunk_size = 256 * 1024  # Apps Script Bridge batas maksimum 262144 byte per permintaan

        path = Path(path)
        path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        try:
            with path.open("wb") as output:
                offset = 0

                while offset < size:
                    panjang = min(
                        chunk_size,
                        size - offset,
                    )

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

                    posisi_awal = result.get("start")
                    posisi_akhir = result.get("end")

                    if (
                        posisi_awal != offset
                        or posisi_akhir != offset + len(chunk) - 1
                    ):
                        raise DriveBridgeError(
                            "Posisi potongan unduhan tidak sesuai"
                        )

                    if len(chunk) != panjang:
                        raise DriveBridgeError(
                            "Ukuran potongan unduhan tidak sesuai "
                            f"(diminta {panjang}, diterima {len(chunk)})"
                        )

                    output.write(chunk)
                    offset += len(chunk)

                    print(
                        "[DRIVE-DOWNLOAD] "
                        f"{offset}/{size} byte"
                    )

            if path.stat().st_size != size:
                raise DriveBridgeError(
                    "Ukuran hasil unduhan tidak cocok"
                )

        except Exception:
            path.unlink(missing_ok=True)
            raise

    def folder_bisa_ditulis(self, folder_id):
        """Melaporkan kapabilitas Google Drive untuk menambahkan anak folder.

        Ini hanya pemeriksaan metadata. Kebijakan Bridge tetap membatasi
        create_upload ke FOLDER_MENUNGGU.
        """

        info = self.folder_info(folder_id)
        return info.get("canAddChildren") is True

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

    def unggah(self, path, folder_id, nama, deskripsi="", guard=None):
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

        if guard is not None:
            guard.assert_active()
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
