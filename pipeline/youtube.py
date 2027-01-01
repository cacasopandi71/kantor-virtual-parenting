
"""Klien YouTube Data API v3 untuk Kantor Virtual Parenting v8.1.

Fitur:
- OAuth menggunakan akun pemilik kanal.
- Unggah resumable.
- Privasi unggahan selalu PRIVATE; publikasi umum dilakukan manual oleh CEO di YouTube Studio.
- Retry terbatas untuk gangguan sementara.
- Pencarian ref menggunakan seluruh pagination.
- Deteksi lebih dari satu video dengan ref yang sama.
- Tidak menganggap kanal kosong jika informasi kanal gagal diperoleh.

Catatan:
- Belum menggantikan pengujian langsung ke YouTube.
- Refresh token harus tersedia melalui GitHub Secrets.
"""

from googleapiclient.discovery import build
from google.auth.exceptions import RefreshError
from google.oauth2.credentials import Credentials


class YouTubeOAuthRefreshError(RuntimeError):
    """Refresh OAuth gagal; hanya kode error aman yang boleh dicatat."""

    _PESAN = {
        "invalid_grant": "refresh token ditolak Google (kedaluwarsa, dicabut, atau tidak cocok dengan OAuth client).",
        "invalid_client": "OAuth Client ID/Client Secret ditolak Google.",
        "unauthorized_client": "OAuth client tidak diizinkan untuk grant yang diminta; periksa konfigurasi OAuth.",
        "access_denied": "akses OAuth ditolak oleh akun Google.",
        "temporarily_unavailable": "layanan OAuth Google sementara tidak tersedia; coba lagi nanti.",
        "server_error": "server OAuth Google mengalami gangguan sementara; coba lagi nanti.",
        "unknown": "refresh OAuth gagal dengan kode yang tidak dikenali; periksa konfigurasi tanpa membagikan kredensial.",
    }

    def __init__(self, code="unknown"):
        self.code = code if code in self._PESAN else "unknown"
        super().__init__(self._PESAN[self.code])


def _oauth_error_code(exc):
    """Ambil kode error OAuth saja; jangan pernah mencetak response/token."""
    for arg in getattr(exc, "args", ()):
        if isinstance(arg, dict):
            code = arg.get("error")
            if isinstance(code, str):
                return code
        if isinstance(arg, str):
            for code in (
                "invalid_grant", "invalid_client", "unauthorized_client",
                "access_denied", "temporarily_unavailable", "server_error",
            ):
                if code in arg:
                    return code
    return "unknown"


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

        try:
            hasil = (
                self.s.channels()
                .list(
                    part="id,contentDetails",
                    mine=True,
                    maxResults=2,
                )
                .execute(num_retries=MAKS_RETRY)
            )
        except RefreshError as exc:
            # Catat kode OAuth yang aman saja. Jangan log body respons,
            # authorization code, access token, refresh token, atau secret.
            raise YouTubeOAuthRefreshError(_oauth_error_code(exc)) from None
        items = hasil.get("items") or []

        # Jika akun memiliki beberapa kanal, jangan memilih kanal pertama
        # secara diam-diam. Identitas harus tunggal dan eksplisit.
        if len(items) != 1:
            raise RuntimeError(
                "Identitas kanal OAuth tidak tunggal atau tidak ditemukan. "
                "Publisher dihentikan untuk pemeriksaan manual."
            )

        info = items[0]
        channel_id = str(info.get("id") or "").strip()

        if not channel_id or channel_id != self.expected_channel_id:
            raise RuntimeError(
                "Kanal OAuth tidak cocok dengan YT_EXPECTED_CHANNEL_ID. "
                "Publisher dihentikan tanpa mengunggah video."
            )

        self._channel_info = info
        return info

    def unggah(
        self,
        path,
        judul,
        deskripsi,
        publish_at=None,
        kategori="26",
        untuk_anak=False,
    ):
        """Unggah video secara resumable dengan privasi PRIVATE."""

        if publish_at:
            raise ValueError(
                "Penjadwalan publikasi otomatis dinonaktifkan. "
                "Publikasi umum dilakukan manual oleh CEO melalui YouTube Studio."
            )

        self._verifikasi_kanal()

        from googleapiclient.http import MediaFileUpload

        status = {
            "privacyStatus": "private",
            "selfDeclaredMadeForKids": bool(untuk_anak),
        }

        # Semua unggahan otomatis dikunci PRIVATE. Persetujuan CEO di dashboard
        # hanya mengizinkan transfer ke kanal; publikasi umum tetap manual.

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
                part="status,processingDetails",
                id=video_id,
            )
            .execute(num_retries=MAKS_RETRY)
        )

        items = hasil.get("items") or []

        if not items:
            return None

        data = items[0].get("status") or {}
        processing = items[0].get("processingDetails") or {}

        return {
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
