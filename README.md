# Kantor Virtual Parenting ID — v8 (staging)

Repositori ini mengembangkan kantor virtual produksi YouTube Shorts parenting berbahasa Indonesia. Dasbor statis tetap disajikan oleh Vercel dari folder `public/`; eksekusi pipeline online dijalankan oleh GitHub Actions pada branch `staging`.

## Kemampuan yang tersedia

- Dasbor dan kontrak `status.json` versi 2 dipertahankan agar kompatibel dengan v7.
- Penulis skrip, Penjaga Fakta, Sutradara Pexels, Edge-TTS, Editor FFmpeg, Google Drive review, dan Publisher YouTube berada di `pipeline/`.
- v8 menambahkan Peneliti, Manajer job, pemeriksaan teknis MP4, dan orkestrator `pipeline.orchestrator`.
- Workflow `Produksi Konten v8` dapat dijalankan manual. Jadwal harian 07:17 WIB hanya aktif jika repository variable `ENABLE_AUTO_PRODUCTION` disetel ke `true`.
- Hasil video dikirim ke folder Google Drive Menunggu-Review. Publisher YouTube tidak dijalankan oleh workflow produksi.

## Persiapan satu kali di branch staging

Salin dan isi konfigurasi berikut (jangan commit kredensial):

```bash
cp config/sumber.example.json config/sumber.json
cp config/drive.example.json config/drive.json
cp musik/licenses.example.json musik/licenses.json
```

1. `config/sumber.json`: ganti semua placeholder dengan URL artikel resmi yang benar dan ringkasan yang ditulis manusia setelah membaca sumber. Jangan masukkan ringkasan buatan model tanpa pemeriksaan.
2. `config/drive.json`: isi ID folder Menunggu-Review, Disetujui, Ditolak, dan identitas pemilik.
3. `musik/licenses.json`: isi metadata lisensi yang benar, termasuk `commercial_use: true` hanya jika lisensi memang mengizinkan penggunaan komersial dan `sumber_url` HTTPS halaman lisensi. Simpan file musik yang dirujuk pada folder `musik/`.
4. Pastikan akun layanan Google dapat menambah berkas ke folder Menunggu-Review, tetapi **tidak dapat menulis** ke folder Disetujui dan Ditolak. Uji dengan satu berkas kecil terlebih dahulu.
5. Pastikan seluruh aset musik boleh digunakan secara komersial dan kewajiban atribusinya tercatat.

## GitHub Secrets dan Variables

Tambahkan pada Settings → Secrets and variables → Actions:

**Secrets**
- `GROQ_API_KEY`
- `PEXELS_API_KEY`
- `GOOGLE_SERVICE_ACCOUNT_JSON` (isi JSON service account sebagai satu secret)
- Opsional: `CEREBRAS_API_KEY`, `MISTRAL_API_KEY`

**Variables**
- `MUSIC_ID`: ID musik yang ada di `musik/licenses.json`.
- `ENABLE_AUTO_PRODUCTION`: isi `true` hanya setelah pengujian manual berhasil.

Nama model di `config/pipeline.json` harus sesuai model yang tersedia di akun penyedia. Provider yang masih bernilai `GANTI` otomatis dilewati.

## Menjalankan produksi online

1. Push perubahan ke branch `staging`.
2. Buka GitHub → Actions → **Produksi Konten v8** → Run workflow.
3. Isi `topik` dan `pilar`, atau kosongkan agar Peneliti memilih berdasarkan katalog sumber.
4. Isi usia sasaran, lalu jalankan.
5. Workflow menjalankan tes, riset, penulisan, pemeriksaan fakta, pencarian footage, TTS, FFmpeg, QC, lalu mengirim MP4 ke Drive Menunggu-Review.
6. Manifes dan `public/status.json` disimpan kembali ke branch `staging`. Vercel akan membuat Preview Deployment untuk branch tersebut jika branch preview diaktifkan.
7. Periksa hasil video dan semua metadata secara manual di Drive. Pindahkan ke Disetujui hanya setelah review manusia.

Jadwal otomatis harian tersedia pada 07:17 WIB, tetapi sengaja nonaktif sampai `ENABLE_AUTO_PRODUCTION=true`. GitHub hanya menjalankan event cron dari branch default; untuk mengaktifkannya, workflow ini harus sudah ada di branch default, walaupun job tetap checkout `staging`. Jangan aktifkan sebelum satu atau beberapa run manual berhasil.

## Uji lokal (opsional untuk pengembang)

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python tools/status_tool.py validate status.example.json
```

Untuk uji end-to-end online, gunakan GitHub Actions karena produksi membutuhkan API key, FFmpeg, dan akses Drive.

## Batasan dan pengaman

- Peneliti dan Penjaga hanya bekerja dari ringkasan sumber di `config/sumber.json`; mereka tidak membuktikan isi halaman secara independen. Pemilik harus memastikan sumber dan ringkasan benar.
- Pipeline v8 saat ini memakai Groq sebagai LLM aktif sesuai konfigurasi contoh, Pexels untuk footage, dan Edge-TTS untuk suara. Fallback provider lain belum dianggap aktif hanya karena tercantum di rantai konfigurasi.
- Jika Pexels, Edge-TTS, Drive, atau konfigurasi musik gagal, workflow berhenti; tidak ada video yang dikirim ke review.
- QC teknis memeriksa MP4, resolusi, stream audio/video, dan durasi. QC tidak menggantikan pemeriksaan editorial manusia.
- Review Drive tetap otoritas persetujuan. Publisher YouTube tetap workflow terpisah dan mengunggah private setelah verifikasi approval dari Drive.
- Branch `staging` adalah lingkungan uji. Jangan gabungkan ke branch produksi sebelum review kode dan hasil Preview Deployment.
- Jangan pernah menaruh API key, refresh token, service-account JSON, atau file token di repositori.

## Struktur tambahan v8

- `pipeline/peneliti.py`: research brief berbasis katalog sumber terkurasi.
- `pipeline/manajer.py`: identitas job dan daftar topik terdahulu.
- `pipeline/qc.py`: QC teknis MP4 melalui ffprobe.
- `pipeline/orchestrator.py`: pipeline online sampai Drive Menunggu-Review.
- `.github/workflows/produksi-v8.yml`: workflow manual dan cron berpagar.
