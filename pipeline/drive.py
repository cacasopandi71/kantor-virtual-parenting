"""Akses Google Drive. Antarmuka yang dibutuhkan alur review ada di kelas DriveNyata
(unggah, info, unduh, folder_bisa_ditulis); pengujian memakai pengganti dengan antarmuka sama.

PERINGATAN: kelas ini BELUM saya uji ke Drive sungguhan. Uji dulu dengan satu berkas kecil.
Akun layanan (service account) tidak punya kuota penyimpanan sendiri; biasanya unggahan ke
folder di "My Drive" pribadi gagal dan Anda butuh Shared Drive (Google Workspace)."""
import io


class DriveNyata:
    def __init__(self, info_kredensial):
        from google.oauth2 import service_account  # pip install google-auth google-api-python-client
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
                                  fields="id,name,parents,description,md5Checksum,trashed").execute()

    def unduh(self, file_id, path):
        from googleapiclient.http import MediaIoBaseDownload
        with open(path, "wb") as f:
            dl = MediaIoBaseDownload(f, self.s.files().get_media(fileId=file_id, supportsAllDrives=True))
            selesai = False
            while not selesai:
                _, selesai = dl.next_chunk()

    def folder_bisa_ditulis(self, folder_id):
        r = self.s.files().get(fileId=folder_id, fields="capabilities(canAddChildren)", supportsAllDrives=True).execute()
        return bool((r.get("capabilities") or {}).get("canAddChildren"))
