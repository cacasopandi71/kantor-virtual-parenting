
"""Klien YouTube Data API v3 untuk Kantor Virtual Parenting v8.1.

Fitur:
- OAuth menggunakan akun pemilik kanal.
- Unggah resumable.
- Privasi unggahan selalu private.
- Retry terbatas untuk gangguan sementara.
- Pencarian ref menggunakan pagination.
- Tidak menganggap kanal kosong jika informasi kanal gagal diperoleh.

Catatan:
- Belum menggantikan pengujian langsung ke YouTube.
- Refresh token harus tersedia melalui GitHub Secrets.
"""

from googleapiclient.discovery import build
from google.oauth2.credentials import Credentials


SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]

TOKEN_URI = "https://oauth2.googleapis.com/token"

UKURAN_CHUNK = 8 * 1024 * 1024
MAKS_RETRY = 5
HASIL_PER_HALAMAN = 50


class YouTubeNyata:
    def __init__(self, client_id, client_secret, refresh_token):
        if not client_id or not client_secret or not refresh_token:
            raise ValueError(
                "Client ID, Client Secret, dan Refresh Token wajib tersedia."
            )

        kred = Credentials(
            None,
            refresh_token=refresh_token,
            client_id=client_id,
            client_secret=client_secret,
            token_uri=TOKEN_URI,
            scopes=SCOPES,
        )

        self.s = build(
            "youtube",
            "v3",
            credentials=kred,
            cache_discovery=False,
        )

    def unggah(
        self,
        path,
        judul,
        deskripsi,
        publish_at=None,
        kategori="26",
        untuk_anak=False,
    ):
        """Unggah video secara resumable dengan privasi private."""

        from googleapiclient.http import MediaFileUpload

        status = {
            "privacyStatus": "private",
            "selfDeclaredMadeForKids": bool(untuk_anak),
        }

        if publish_at:
            status["publishAt"] = publish_at

        body = {
            "snippet": {
                "title": judul,
                "description": deskripsi,
                "categoryId": str(kategori),
            },
            "status": status,
        }

        req = self.s.videos().insert(
            part="snippet,status",
            body=body,
            media_body=MediaFileUpload(
                str(path),
                mimetype="video/mp4",
                resumable=True,
                chunksize=UKURAN_CHUNK,
            ),
        )

        resp = None

        while resp is None:
            # Retry hanya untuk gangguan sementara yang dikenali
            # oleh pustaka Google API.
            _, resp = req.next_chunk(
                num_retries=MAKS_RETRY
            )

        if not isinstance(resp, dict) or not resp.get("id"):
            raise RuntimeError(
                "YouTube tidak mengembalikan ID video yang valid."
            )

        return resp["id"]

    def status(self, video_id):
        """Mengambil status privasi dan status unggahan video."""

        if not video_id:
            raise ValueError("Video ID tidak boleh kosong.")

        hasil = (
            self.s.videos()
            .list(
                part="status",
                id=video_id,
            )
            .execute(num_retries=MAKS_RETRY)
        )

        items = hasil.get("items") or []

        if not items:
            return None

        data = items[0].get("status") or {}

        return {
            "privasi": data.get("privacyStatus"),
            "unggah": data.get("uploadStatus"),
        }

    def cari_ref(self, ref):
        """Mencari penanda ref pada seluruh halaman unggahan kanal.

        Mengembalikan ID video jika ditemukan.
        Mengembalikan None hanya setelah seluruh halaman diperiksa.

        Jika API gagal, exception diteruskan agar Publisher tidak
        menganggap kegagalan pencarian sebagai video tidak ditemukan.
        """

        if not isinstance(ref, str) or not ref.strip():
            raise ValueError("Ref pencarian tidak boleh kosong.")

        penanda = f"(ref: {ref})"

        kanal_result = (
            self.s.channels()
            .list(
                part="contentDetails",
                mine=True,
                maxResults=1,
            )
            .execute(num_retries=MAKS_RETRY)
        )

        kanal_items = kanal_result.get("items") or []

        if not kanal_items:
            raise RuntimeError(
                "Informasi kanal YouTube pemilik tidak ditemukan."
            )

        content = (
            kanal_items[0]
            .get("contentDetails") or {}
        )

        playlists = (
            content.get("relatedPlaylists") or {}
        )

        playlist_id = playlists.get("uploads")

        if not playlist_id:
            raise RuntimeError(
                "Playlist unggahan kanal tidak ditemukan."
            )

        page_token = None

        while True:
            args = {
                "part": "snippet",
                "playlistId": playlist_id,
                "maxResults": HASIL_PER_HALAMAN,
            }

            if page_token:
                args["pageToken"] = page_token

            hasil = (
                self.s.playlistItems()
                .list(**args)
                .execute(num_retries=MAKS_RETRY)
            )

            for item in hasil.get("items") or []:
                snippet = item.get("snippet") or {}
                deskripsi = snippet.get("description") or ""

                if penanda in deskripsi:
                    resource = (
                        snippet.get("resourceId") or {}
                    )

                    video_id = resource.get("videoId")

                    if video_id:
                        return video_id

            page_token = hasil.get("nextPageToken")

            if not page_token:
                break

        return None
