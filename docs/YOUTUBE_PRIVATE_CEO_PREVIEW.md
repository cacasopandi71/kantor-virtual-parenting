# YouTube PRIVATE Preview — GitHub Actions Artifact

Alur pratinjau pilot memakai satu GitHub Actions Artifact sebagai paket staging. Google Drive dan Drive Bridge tidak digunakan pada jalur ini.

## 1. Render dan paket review

Jalankan workflow **Remotion Illustrated Pilot (Manual, Private Review Only)** pada branch fitur yang memuat workflow ini. Render menghasilkan satu artifact bernama:

`albiruni-illustrated-pilot-private-review`

Artifact memuat:
- `albiruni-illustrated-pilot.mp4`
- `pilot-manifest.json` (manifest kanonik pendamping MP4)
- contact sheet, ffprobe report, metadata narasi, dan laporan level audio.

Manifest dibuat dari source script dan production evidence di repositori. Workflow mengikat nama file, ukuran, dan SHA-256 MP4 ke manifest. Manifest harus `stage=ceo` dan `status=waiting`. Retensi artifact adalah tujuh hari.

## 2. Upload PRIVATE langsung dari artifact

Setelah render workflow selesai dengan status sukses, catat **Run ID**-nya. Buka workflow **YouTube PRIVATE Preview — CEO Review** pada branch `main`, lalu masukkan:
- `content_id`: ID di dalam manifest artifact.
- `artifact_run_id`: Run ID workflow Remotion yang berhasil.

Workflow upload memverifikasi bahwa Run ID berasal dari workflow Remotion pilot, artifact bernama tepat dan belum kedaluwarsa, ID manifest cocok, ukuran dan SHA-256 MP4 cocok, bukti produksi lolos, serta Remotion review gate lolos. Paket diunduh langsung dari GitHub Actions; tidak ada Drive.

Sebelum upload, workflow memerlukan konfigurasi YouTube OAuth yang sudah tersedia: `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN`, dan `YT_EXPECTED_CHANNEL_ID`. Tidak diperlukan kredensial Drive Bridge.

Upload memakai scope yang telah ada:
- `youtube.upload` untuk mengunggah video dengan `privacyStatus=private`.
- `youtube.readonly` untuk mencari ref, memverifikasi kanal, dan memeriksa status video.

Niat upload disimpan terlebih dahulu. Jika runner terputus setelah YouTube menerima upload, percobaan berikutnya mencari ref yang sama dan merekonsiliasi; sistem tidak melakukan upload kedua secara buta. State manifest disimpan ke `main` hanya oleh workflow manual yang dibatasi ke akun pemilik repositori.

## 3. Keputusan CEO

Video harus tetap PRIVATE selama menunggu review. CEO melakukan tindakan secara manual di YouTube Studio:
- Disetujui: CEO mengubah visibilitas menjadi PUBLIC.
- Ditolak: CEO menghapus video.
- Belum diputuskan: biarkan PRIVATE.

Workflow pencatatan keputusan hanya memverifikasi hasil menggunakan `youtube.readonly`. Workflow tersebut tidak mengubah visibilitas atau menghapus video melalui API. Keputusan pertama tidak dapat ditimpa.

## Pengamanan dan batasan

- Workflow upload hanya dapat dijalankan secara manual dari `main` oleh `cacasopandi71`.
- Workflow render dan upload terpisah; render tidak mengunggah ke YouTube.
- Artifact harus berasal dari workflow Remotion pilot yang sukses dan masih dalam masa retensi.
- Tidak ada Google Drive, deploy Vercel/Netlify, publikasi otomatis, atau penghapusan otomatis.
- Menggabungkan PR hanya mengaktifkan workflow manual; tidak otomatis menjalankan render maupun upload.
