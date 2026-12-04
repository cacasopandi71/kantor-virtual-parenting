
"""Klien YouTube Data API v3 untuk Kantor Virtual Parenting v8.1.

Fitur:
- OAuth menggunakan akun pemilik kanal.
- Unggah resumable.
- Privasi unggahan PUBLIC setelah persetujuan CEO terverifikasi.
- Retry terbatas untuk gangguan sementara.
- Pencarian ref menggunakan seluruh pagination.
- Deteksi lebih dari satu video dengan ref yang sama.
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


class RefYouTubeDuplikat(RuntimeError):
    """Lebih dari satu video ditemukan dengan penanda ref yang sama."""

    def __init__(self, ref, video_ids):
        self.ref = ref
        self.video_ids = tuple(video_ids)

        super().__init__(
            f"Ditemukan {len(self.video_ids)} video dengan ref "
            f"{ref}. Proses dihentikan untuk pemeriksaan manual."
        )


class YouTubeNyata:
    def __init__(
        self,
        client_id,
        client_secret,
        refresh_token,
        expected_channel_id,
    ):
        if not client_id or not client_secret or not refresh_token:
            raise ValueError(
                "Client ID, Client Secret, dan Refresh Token wajib tersedia."
            )

        if not isinstance(expected_channel_id, str) or not expected_channel_id.strip():
            raise ValueError(
                "YT_EXPECTED_CHANNEL_ID wajib dikonfigurasi sebelum Publisher digunakan."
            )

        self.expected_channel_id = expected_channel_id.strip()
        self._channel_info = None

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

    def _verifikasi_kanal(self):
        """Pastikan OAuth hanya terhubung ke kanal tujuan yang dikonfigurasi."""

        if self._channel_info is not None:
            return self._channel_info

        # Ambil seluruh kanal yang dapat diakses OAuth. Akun dapat memiliki
        # beberapa Brand Account; hanya ID yang dikonfigurasi yang boleh dipilih.
        page_token = None
        token_yang_dilihat = set()
        cocok = []

        while True:
            if page_token:
                if page_token in token_yang_dilihat:
                    raise RuntimeError(
                        "Pagination daftar kanal YouTube mengulang token."
                    )
                token_yang_dilihat.add(page_token)

            hasil = (
                self.s.channels()
                .list(
                    part="id,contentDetails",
                    mine=True,
                    maxResults=50,
                    **({"pageToken": page_token} if page_token else {}),
                )
                .execute(num_retries=MAKS_RETRY)
            )
            items = hasil.get("items") or []
            cocok.extend(
                info for info in items
                if str(info.get("id") or "").strip()
                == self.expected_channel_id
            )

            page_token = hasil.get("nextPageToken")
            if not page_token:
                break

        if len(cocok) != 1:
            raise RuntimeError(
                "YT_EXPECTED_CHANNEL_ID tidak ditemukan secara unik "
                "pada kanal yang dapat diakses OAuth. Publisher dihentikan."
            )

        self._channel_info = cocok[0]
        return self._channel_info

    def unggah(
        self,
        path,
        judul,
        deskripsi,
        publish_at=None,
        kategori="26",
        untuk_anak=False,
    ):
        """Unggah video secara resumable dengan privasi PUBLIC setelah approval sah."""

        if publish_at:
            raise ValueError(
                "Penjadwalan publikasi otomatis dinonaktifkan. "
                "Unggah PUBLIC hanya dapat dijalankan melalui persetujuan CEO dashboard."
            )

        self._verifikasi_kanal()

        from googleapiclient.http import MediaFileUpload

        status = {
            "privacyStatus": "public",
            "selfDeclaredMadeForKids": bool(untuk_anak),
        }

        # Visibilitas PUBLIC ditetapkan pada saat insert, setelah
        # endpoint CEO menyimpan approval yang ditandatangani.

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
            _, resp = req.next_chunk(
                num_retries=MAKS_RETRY
            )

        if not isinstance(resp, dict) or not resp.get("id"):
            raise RuntimeError(
                "YouTube tidak mengembalikan ID video yang valid."
            )

        return resp["id"]

    def status(self, video_id):
        """Mengambil privasi, status unggahan, dan pemrosesan video."""

        if not video_id:
            raise ValueError("Video ID tidak boleh kosong.")

        self._verifikasi_kanal()

        hasil = (
            self.s.videos()
            .list(
                part="snippet,status,processingDetails",
                id=video_id,
            )
            .execute(num_retries=MAKS_RETRY)
        )

        items = hasil.get("items") or []

        if not items:
            return None

        video = items[0]
        snippet = video.get("snippet") or {}
        channel_id = str(snippet.get("channelId") or "").strip()
        if channel_id != self.expected_channel_id:
            raise RuntimeError(
                "Video ID tidak dimiliki YT_EXPECTED_CHANNEL_ID. "
                "Rekonsiliasi dihentikan."
            )

        data = video.get("status") or {}
        processing = video.get("processingDetails") or {}

        return {
            "channel_id": channel_id,
            "privasi": data.get("privacyStatus"),
            "unggah": data.get("uploadStatus"),
            "pemrosesan": processing.get("processingStatus"),
        }

    def cari_ref(self, ref):
        """Mencari penanda ref pada seluruh halaman unggahan kanal.

        Mengembalikan ID video jika tepat satu video ditemukan.

        Mengembalikan None hanya setelah seluruh halaman diperiksa
        dan tidak ada video yang cocok.

        Jika lebih dari satu video ditemukan, melempar
        RefYouTubeDuplikat.

        Jika API gagal, exception diteruskan agar Publisher tidak
        menganggap kegagalan pencarian sebagai video tidak ditemukan.
        """

        if not isinstance(ref, str) or not ref.strip():
            raise ValueError("Ref pencarian tidak boleh kosong.")

        penanda = f"(ref: {ref})"

        def deskripsi_memuat_ref(deskripsi):
            # Ref harus menjadi satu baris tersendiri. Pencarian substring
            # dapat salah mencocokkan ref yang hanya memiliki prefiks sama.
            return any(
                baris.strip() == penanda
                for baris in str(deskripsi or "").splitlines()
            )

        kanal_info = self._verifikasi_kanal()

        content = (
            kanal_info.get("contentDetails") or {}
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
        token_yang_dilihat = set()
        video_cocok = {}

        while True:
            if page_token:
                if page_token in token_yang_dilihat:
                    raise RuntimeError(
                        "Pagination YouTube mengulang token halaman. "
                        "Pencarian dihentikan agar tidak terjadi loop."
                    )

                token_yang_dilihat.add(page_token)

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

                if not deskripsi_memuat_ref(deskripsi):
                    continue

                resource = (
                    snippet.get("resourceId") or {}
                )

                video_id = resource.get("videoId")

                if video_id:
                    # Gunakan dictionary agar satu video ID yang
                    # terulang dalam respons tidak dihitung dua kali.
                    video_cocok[video_id] = True

            page_token = hasil.get("nextPageToken")

            if not page_token:
                break

        video_ids = list(video_cocok)

        if len(video_ids) > 1:
            raise RefYouTubeDuplikat(
                ref,
                video_ids,
            )

        if len(video_ids) == 1:
            return video_ids[0]

        return None
