# Panduan aktivasi v8.1 pada GitHub dan Vercel

## A. Siapkan branch tujuan (misalnya main)

Gunakan branch yang memang ingin dijadikan sumber produksi, misalnya `main`. Buat backup/tag v7 sebelum menimpa file. Workflow v8.1 akan berjalan dan menyimpan hasil pada branch tempat workflow dipicu; jadwal otomatis berjalan dari branch default GitHub.

## B. Tambahkan konfigurasi operasional

Buat `config/sumber.json`, `config/drive.json`, `musik/licenses.json`, serta opsional `config/mixkit_fallback.json` berdasarkan file `.example.json`. File konfigurasi tersebut bukan tempat menyimpan API key. Periksa bahwa tidak ada teks `GANTI` tersisa pada konfigurasi aktif.

Untuk setiap sumber fakta, catat URL artikel resmi dan ringkasan yang ditulis setelah pembacaan manusia. Untuk setiap musik, simpan lisensi, sumber, hak komersial, atribusi, dan nama file lokal.

## C. Secrets dan variables GitHub

Settings → Secrets and variables → Actions → New repository secret:

- `GROQ_API_KEY`
- `PIXABAY_API_KEY`
- `DRIVE_BRIDGE_URL + DRIVE_BRIDGE_SECRET`
- Opsional: `CEREBRAS_API_KEY`, `MISTRAL_API_KEY`

Repository variables:

- `MUSIC_ID`: kunci musik dari `musik/licenses.json`.
- `ENABLE_AUTO_PRODUCTION`: biarkan tidak ada atau `false` sampai run manual sukses.

## D. Hak akses Google Drive

Akun layanan perlu akses untuk mengunggah ke folder Menunggu-Review. Untuk folder Disetujui dan Ditolak, akun layanan harus hanya memiliki akses baca. Implementasi review menolak keputusan jika akun layanan ternyata dapat menulis ke folder keputusan.

Jika memakai Shared Drive, pastikan konfigurasi Google Drive API dan izin anggota mendukung operasi yang dibutuhkan. Jangan gunakan `--izin-longgar` dalam produksi.

## E. Jalankan workflow manual

GitHub → Actions → Produksi Konten v8.1 — Pixabay + Mixkit → Run workflow. Mulai dari satu topik sederhana pada pilar `permainan_5_menit` atau `kalimat_ajaib`. Setelah sukses, periksa video, subtitle, lisensi, kredit, sumber, dan checksum di Drive.

## F. Vercel

Pastikan Production Branch Vercel sesuai branch yang dipilih. Push ke branch tersebut dapat langsung memicu deployment produksi.

## G. Aktivasi cron

Hanya setelah run manual stabil dan review manusia berjalan benar, set repository variable `ENABLE_AUTO_PRODUCTION` menjadi `true`. Workflow kemudian mencoba produksi setiap hari pukul 07:17 WIB. Perhatikan bahwa GitHub Actions cron tidak menjamin eksekusi tepat pada menit yang dijadwalkan.


## Pixabay sebagai sumber utama dan Mixkit sebagai cadangan

1. Buat akun Pixabay dan dapatkan API key melalui [dokumentasi API Pixabay](https://pixabay.com/api/docs/). Simpan sebagai GitHub Secret `PIXABAY_API_KEY`. Secret lama `PIXABAY_API_KEY` tidak lagi digunakan.
2. Pipeline menggunakan endpoint video Pixabay, mengutamakan klip potret, dan meng-cache respons pencarian selama 24 jam. Workflow memulihkan cache melalui GitHub Actions cache. API Pixabay membatasi default 100 permintaan per 60 detik dan melarang kueri otomatis berlebihan serta unduhan massal; sistem hanya mencari klip yang diperlukan untuk produksi.
3. Untuk Mixkit, salin `config/mixkit_fallback.example.json` menjadi `config/mixkit_fallback.json`. Unduh hanya item yang halaman lisensinya menyatakan **Stock Video Free License**. Restricted License tidak boleh dipakai untuk video YouTube atau proyek komersial, simpan file pada `assets/mixkit/`, dan isi metadata lengkap.
4. Cadangan Mixkit bersifat manual dan lokal, bukan API otomatis. File harus benar-benar tersedia pada runner GitHub Actions. Jangan menaruh secret atau kredensial di katalog ini.
5. Jika Pixabay gagal dan tidak ada klip Mixkit yang cocok/tersedia, job berhenti; tidak membuat video dengan footage tanpa sumber.

Referensi resmi: [Pixabay API](https://pixabay.com/api/docs/), [Pixabay Content License](https://pixabay.com/service/license-summary/), [Mixkit Free License](https://mixkit.co/license/modal/videoFree/), [Mixkit Restricted License](https://mixkit.co/license/modal/videoRestricted/).
