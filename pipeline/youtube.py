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
