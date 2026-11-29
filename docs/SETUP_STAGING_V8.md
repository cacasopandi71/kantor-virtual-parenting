# Panduan aktivasi v8 pada GitHub staging dan Vercel

## A. Buat branch staging

Jika belum ada:

```bash
git switch -c staging
git push -u origin staging
```

Jika sudah ada, pindah ke branch tersebut dan gabungkan paket v8 melalui Pull Request.

## B. Tambahkan konfigurasi operasional

Buat `config/sumber.json`, `config/drive.json`, dan `musik/licenses.json` berdasarkan file `.example.json`. File konfigurasi tersebut bukan tempat menyimpan API key. Periksa bahwa tidak ada teks `GANTI` tersisa pada konfigurasi aktif.

Untuk setiap sumber fakta, catat URL artikel resmi dan ringkasan yang ditulis setelah pembacaan manusia. Untuk setiap musik, simpan lisensi, sumber, hak komersial, atribusi, dan nama file lokal.

## C. Secrets dan variables GitHub

Settings → Secrets and variables → Actions → New repository secret:

- `GROQ_API_KEY`
- `PEXELS_API_KEY`
- `GOOGLE_SERVICE_ACCOUNT_JSON`
- Opsional: `CEREBRAS_API_KEY`, `MISTRAL_API_KEY`

Repository variables:

- `MUSIC_ID`: kunci musik dari `musik/licenses.json`.
- `ENABLE_AUTO_PRODUCTION`: biarkan tidak ada atau `false` sampai run manual sukses.

## D. Hak akses Google Drive

Akun layanan perlu akses untuk mengunggah ke folder Menunggu-Review. Untuk folder Disetujui dan Ditolak, akun layanan harus hanya memiliki akses baca. Implementasi review menolak keputusan jika akun layanan ternyata dapat menulis ke folder keputusan.

Jika memakai Shared Drive, pastikan konfigurasi Google Drive API dan izin anggota mendukung operasi yang dibutuhkan. Jangan gunakan `--izin-longgar` dalam produksi.

## E. Jalankan workflow manual

GitHub → Actions → Produksi Konten v8 → Run workflow. Mulai dari satu topik sederhana pada pilar `permainan_5_menit` atau `kalimat_ajaib`. Setelah sukses, periksa video, subtitle, lisensi, kredit, sumber, dan checksum di Drive.

## F. Vercel

Pertahankan konfigurasi Production Branch yang sekarang. Jika Production Branch adalah `main`, push ke `staging` hanya membuat Preview Deployment (bila Preview Deployments aktif) dan tidak mengganti situs produksi. Pastikan Preview Deployment mengambil `public/status.json` dari branch staging. Setelah lolos uji, gabungkan PR ke branch Production Vercel.

## G. Aktivasi cron

Hanya setelah run manual stabil dan review manusia berjalan benar, set repository variable `ENABLE_AUTO_PRODUCTION` menjadi `true`. Workflow kemudian mencoba produksi setiap hari pukul 07:17 WIB. Perhatikan bahwa GitHub Actions cron tidak menjamin eksekusi tepat pada menit yang dijadwalkan.
