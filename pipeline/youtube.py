"""Klien YouTube Data API (unggah, status, cari ref). BELUM diuji ke YouTube sungguhan.
Unggah memerlukan OAuth atas nama pemilik kanal (akun layanan tidak bisa). Simpan client id, client secret,
dan refresh token di GitHub Secrets. Proyek API yang belum lolos audit mengunci unggahan menjadi private."""


class YouTubeNyata:
    def __init__(self, client_id, client_secret, refresh_token):
        from google.oauth2.credentials import Credentials  # pip install google-auth google-api-python-client
        from googleapiclient.discovery import build
        kred = Credentials(None, refresh_token=refresh_token, client_id=client_id, client_secret=client_secret,
                           token_uri="https://oauth2.googleapis.com/token",
                           scopes=["https://www.googleapis.com/auth/youtube.upload",
                                   "https://www.googleapis.com/auth/youtube.readonly"])
        self.s = build("youtube", "v3", credentials=kred, cache_discovery=False)

    def unggah(self, path, judul, deskripsi, publish_at=None, kategori="26", untuk_anak=False):
        from googleapiclient.http import MediaFileUpload
        status = {"privacyStatus": "private", "selfDeclaredMadeForKids": untuk_anak}
        if publish_at:
            status["publishAt"] = publish_at
        body = {"snippet": {"title": judul, "description": deskripsi, "categoryId": kategori}, "status": status}
        req = self.s.videos().insert(part="snippet,status", body=body,
                                     media_body=MediaFileUpload(str(path), mimetype="video/mp4", resumable=True,
                                                                chunksize=8 * 1024 * 1024))
        resp = None
        while resp is None:
            _, resp = req.next_chunk()
        return resp["id"]

    def status(self, video_id):
        """{'privasi','unggah'} atau None bila video tidak ditemukan."""
        it = self.s.videos().list(part="status", id=video_id).execute().get("items", [])
        return {"privasi": it[0]["status"].get("privacyStatus"), "unggah": it[0]["status"].get("uploadStatus")} if it else None

    def cari_ref(self, ref):
        """Cari video di daftar unggahan kanal yang deskripsinya memuat ref; kembalikan id atau None."""
        kanal = self.s.channels().list(part="contentDetails", mine=True).execute()["items"][0]
        pl = kanal["contentDetails"]["relatedPlaylists"]["uploads"]
        for it in self.s.playlistItems().list(part="snippet", playlistId=pl, maxResults=25).execute().get("items", []):
            if ref in (it["snippet"].get("description") or ""):
                return it["snippet"]["resourceId"]["videoId"]
        return None
