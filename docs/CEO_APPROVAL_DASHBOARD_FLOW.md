# Persetujuan CEO dari Dashboard — Rancangan Implementasi

## Keputusan produk

Gunakan satu tombol **Setujui & Upload ke YouTube** pada dashboard CEO. Hanya sesi Google OAuth yang terikat pada `CEO_GOOGLE_EMAIL=caca.sopandi@gmail.com` yang boleh menjalankan tindakan ini. CEO tidak perlu memindahkan file secara manual di Google Drive.

Visibilitas YouTube yang ditetapkan adalah **PUBLIC**, tetapi implementasi tidak boleh melakukan unggahan nyata sebelum perubahan digabungkan, Production diaktifkan, dan CEO memberikan persetujuan operasional terpisah.

## Alur yang dituju

1. Dashboard hanya menampilkan tombol untuk paket video yang benar-benar berada pada tahap CEO dan berstatus menunggu.
2. CEO meninjau video, metadata, thumbnail, dan kelengkapan paket.
3. Satu klik mengirim permintaan POST same-origin ke endpoint CEO yang memvalidasi sesi, email allowlist, metode, Origin/Fetch Metadata, dan idempotency key.
4. Backend membuat catatan persetujuan yang mengikat identitas Google CEO, waktu server, ID paket, ID video, ID JSON pendamping, dan checksum video.
5. Backend memanggil Drive Bridge melalui HMAC bertimestamp dan nonce. Bridge memverifikasi kedua file masih berada di folder Menunggu-Review, nama/MIME/relasi paket cocok, lalu memindahkan video dan JSON ke Disetujui. Operasi harus idempotent; keadaan parsial harus dapat dipulihkan dan tidak boleh memicu upload.
6. Setelah kedua file dan catatan persetujuan terverifikasi, backend meminta GitHub Actions menjalankan Publisher untuk paket tersebut. Trigger harus terbatas pada workflow dan branch yang diizinkan.
7. Publisher memverifikasi catatan persetujuan server-side, lokasi kedua file, checksum, channel ID, dan idempotency sebelum memanggil YouTube Data API.
8. YouTube menerima privacyStatus PUBLIC pada permintaan insert. Publisher memverifikasi status privasi dan pemrosesan sebelum menandai paket selesai.
9. Dashboard menampilkan status aktual. Gagal, timeout, atau status yang tidak pasti harus berhenti tertutup dan dapat direkonsiliasi tanpa unggah ganda.

## Perubahan arsitektur

- Drive Activity API tidak lagi menjadi prasyarat pembuktian persetujuan. Bukti otoritatif adalah sesi CEO tervalidasi di backend dan catatan persetujuan yang dibuat backend sebelum pemindahan.
- Drive Bridge tetap berjalan dengan akses terbatas dan HMAC. Bridge tidak menerima identitas CEO yang diklaim browser sebagai bukti; backend hanya memanggilnya setelah memvalidasi sesi CEO.
- Tombol tidak boleh melakukan pemindahan Drive langsung dari browser dan tidak boleh menaruh rahasia Drive/GitHub di HTML.
- Publisher tidak boleh lagi menerima keputusan hanya karena file ditemukan di folder Disetujui. Ia harus memverifikasi catatan persetujuan yang cocok dengan paket dan checksum.
- Retry tombol untuk paket yang sudah disetujui harus melanjutkan dispatch/reconciliation, bukan membuat persetujuan baru atau mengunggah ulang.
- Manual workflow lama dan jalur upload PRIVATE tidak boleh dibiarkan sebagai jalur alternatif yang dapat melewati persetujuan dashboard.

## Konfigurasi yang perlu disiapkan sebelum integrasi

Variabel/secret server-side yang diperlukan:
- `DRIVE_BRIDGE_URL` (URL Apps Script Bridge yang sudah dipakai workflow).
- `DRIVE_BRIDGE_SECRET` (secret HMAC yang sama dengan GitHub Actions).
- `GITHUB_ACTIONS_TOKEN` (fine-grained token milik akun CEO, dibatasi ke repository ini dan izin Actions: write; tidak pernah dikirim ke browser).
- Konfigurasi ID folder Drive dan `YT_EXPECTED_CHANNEL_ID` tetap menjadi sumber konfigurasi yang tervalidasi.

Token GitHub hanya digunakan backend untuk dispatch workflow Publisher. Nilainya tidak boleh ditulis ke log, respons API, file repo, atau HTML.

## Batas keselamatan implementasi

- Tidak mengaktifkan Drive Activity API.
- Tidak memindahkan file nyata saat pengujian CI.
- Tidak melakukan upload YouTube nyata pada pengujian.
- Tidak menggabungkan PR atau melakukan deployment Production tanpa persetujuan CEO.
- Semua kondisi tidak lengkap, identitas tidak cocok, paket tidak cocok, file berubah, atau respons eksternal tidak pasti harus fail-closed.
