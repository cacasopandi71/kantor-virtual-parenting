# Catatan perubahan v7 → v8

## Dipertahankan dari v7

- `public/index.html`, `vercel.json`, dan kontrak `status.json` schema versi 2.
- Modul Penulis, Penjaga, Sutradara Pixabay, Edge-TTS, Editor FFmpeg, Google Drive review, dan Publisher YouTube.
- Verifikasi persetujuan Drive berbasis posisi folder, izin baca, dan checksum.
- Publisher tetap mengunggah private dan memeriksa approval dari Drive.

## Ditambahkan

- `pipeline/peneliti.py`: research brief terikat pada katalog sumber resmi yang disiapkan manusia.
- `pipeline/manajer.py`: ID job dan daftar judul terdahulu untuk mengurangi duplikasi.
- `pipeline/qc.py`: validasi MP4 melalui ffprobe.
- `pipeline/orchestrator.py`: alur online sampai video masuk Menunggu-Review.
- `.github/workflows/produksi-v8.yml`: workflow manual dan cron berpagar, checkout dan commit kembali ke branch pemicu workflow.
- `tests/test_v8_foundation.py` dan `tests/test_qc.py`.
- Uji dasbor Chromium dimasukkan ke workflow CI.
- Validasi musik diperketat: lisensi komersial harus eksplisit dan URL halaman lisensi HTTPS wajib dicatat.

## Perubahan operasional

- Tambahkan GitHub Secrets `GROQ_API_KEY`, `PIXABAY_API_KEY`, `DRIVE_BRIDGE_URL + DRIVE_BRIDGE_SECRET`.
- Tambahkan repository variable `MUSIC_ID`.
- Isi `config/sumber.json`, `config/drive.json`, dan `musik/licenses.json` sebelum menjalankan workflow.
- Cron harian nonaktif secara default; aktifkan `ENABLE_AUTO_PRODUCTION=true` setelah run manual berhasil. GitHub hanya menjalankan schedule dari branch default, workflow memproses branch default tersebut.

## Pengujian pada paket ini

- 55 pengujian Python lulus pada lingkungan pengembangan.
- `status.example.json` lolos validasi.
- File Python berhasil dikompilasi dan file JavaScript tes lolos `node --check`.
- Tes browser Playwright belum dijalankan di lingkungan pengembangan; workflow CI v8 akan memasang Chromium dan menjalankannya di GitHub Actions.
- Tidak ada uji API sungguhan ke Groq, Pixabay, Google Drive, Edge-TTS, atau YouTube dalam pembuatan paket ini.


## Pembaruan footage v8.1

- Mengganti integrasi Pexels menjadi Pixabay Video API sebagai sumber footage otomatis utama.
- Menambahkan cache respons pencarian 24 jam dan pemulihan cache lintas-run GitHub Actions.
- Menambahkan katalog lokal Mixkit sebagai cadangan manual, dengan penolakan otomatis untuk Restricted License dan file yang tidak tersedia.
- Menghapus kebutuhan secret `PIXABAY_API_KEY`; gunakan `PIXABAY_API_KEY`.
