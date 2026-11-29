# Pipeline Kantor Virtual Parenting — v8

## Alur produksi online

`GitHub Actions (staging) → Manajer → Peneliti → Penulis → Penjaga Fakta → Sutradara Pexels → Pengisi Suara Edge-TTS → Editor FFmpeg → QC → Google Drive Menunggu-Review`

Publisher YouTube tetap workflow terpisah. Ia hanya boleh dijalankan setelah `pipeline.review` merekonsiliasi keputusan pemilik dari folder Drive Disetujui dan memverifikasi checksum.

## Modul utama

| Modul | Tanggung jawab |
|---|---|
| `pipeline/manajer.py` | Membuat ID job dan menghindari topik/judul yang sudah ada |
| `pipeline/peneliti.py` | Menyusun research brief hanya dari sumber yang dikurasi manusia |
| `pipeline/penulis.py` | Menghasilkan skrip JSON dan mengganti sumber model dengan entri katalog resmi |
| `pipeline/penjaga.py` | Menilai kehangatan, akurasi, kesesuaian usia, dan verdict klaim; menulis ulang bila perlu |
| `pipeline/sutradara.py` | Mencari footage potret Pexels dan mencatat ID, URL, serta kreator |
| `pipeline/suara.py` | Membuat narasi per adegan melalui Edge-TTS |
| `pipeline/editor.py` | Merender MP4 vertikal 1080x1920, 30 fps, subtitle ASS, musik, dan loudnorm |
| `pipeline/qc.py` | Memeriksa MP4 dengan ffprobe: resolusi, durasi, dan stream audio/video |
| `pipeline/produksi.py` | Menghubungkan footage, TTS, lisensi musik, kredit, dan editor |
| `pipeline/review.py` | Mengirim hasil ke Menunggu-Review dan membaca keputusan Drive |
| `pipeline/orchestrator.py` | Menjalankan seluruh tahapan sampai Drive Menunggu-Review |
| `pipeline/publisher.py` | Mengunggah video yang sudah disetujui ke YouTube sebagai private |

## Sumber fakta

`config/sumber.json` harus diisi manual berdasarkan sumber yang benar-benar dibaca. Peneliti dan Penjaga tidak membuka web; keduanya memakai ringkasan manusia di katalog tersebut. Peneliti tidak boleh mengarang URL atau ID sumber. Penulis hanya dapat mengutip ID dari katalog dan `script_schema.py` memeriksa domain resmi IDAI/WHO/CDC.

Khusus pilar `kenapa_anak_begitu` dan `tonggak_perkembangan`, skrip wajib memiliki klaim bersumber dan rujukan profesional. Tidak ada klaim medis atau diagnosis. Untuk masalah serius, arahkan ke dokter anak atau psikolog. LLM bukan pengganti pemeriksaan manusia.

## Lisensi aset

`musik/licenses.json` harus memuat `judul`, `berkas`, `lisensi`, `atribusi`, `commercial_use`, dan `sumber_url`. `commercial_use` harus bernilai boolean `true` hanya setelah lisensi diperiksa. `credits.py` menolak musik tanpa izin komersial eksplisit atau URL lisensi HTTPS. File musik harus ada di folder `musik/`.

Klip Pexels dicatat dengan provider, ID, URL halaman, dan nama kreator. Kredit dimasukkan ke deskripsi YouTube oleh publisher.

## Penyimpanan dan concurrency

Manifes disimpan sebagai JSON di `state/manifests/`. Workflow produksi memiliki concurrency group tunggal dan `cancel-in-progress: false`, sehingga dua job produksi tidak menulis manifes bersamaan. `review.py` menulis manifes secara atomik menggunakan file sementara lalu `os.replace`.

Workflow produksi melakukan commit manifes dan `public/status.json` ke branch `staging`. Jangan menjalankan beberapa workflow yang menulis state pada group berbeda.

## Menjalankan online

- Manual: Actions → Produksi Konten v8 → Run workflow.
- Terjadwal: cron 07:17 WIB, tetapi job hanya berjalan bila repository variable `ENABLE_AUTO_PRODUCTION=true`.
- GitHub menjalankan workflow `schedule` hanya dari branch default. Untuk memakai cron, file workflow ini harus sudah tersedia di branch default; job tetap checkout dan memproses branch `staging`.
- Workflow produksi memerlukan `GROQ_API_KEY`, `PEXELS_API_KEY`, `GOOGLE_SERVICE_ACCOUNT_JSON`, variable `MUSIC_ID`, serta file konfigurasi aktif.

## Status dan dasbor

`tools/status_tool.py` membangun `public/status.json` schema versi 2. Struktur status publik tetap kompatibel dengan `public/index.html` v7. Detail internal seperti skrip, klaim, checksum, dan approval tidak diterbitkan ke status publik.

## Batas implementasi v8

- Provider LLM aktif ditentukan oleh `config/pipeline.json` dan secret yang tersedia. Nama model yang tidak valid atau API key kosong akan gagal dan router mencoba provider berikutnya yang dikonfigurasi.
- Implementasi TTS produksi saat ini Edge-TTS saja; rantai TTS cadangan belum disediakan oleh workflow v8.
- Pencarian footage produksi saat ini Pexels saja. Pixabay dan ilustrasi AI belum aktif sebagai fallback.
- QC teknis tidak memverifikasi kebenaran editorial, lisensi footage secara hukum, sinkronisasi subtitle secara semantik, atau ketiadaan seluruh frame hitam. Review manusia tetap wajib.
- Integrasi Drive dan YouTube belum dianggap tervalidasi sampai diuji menggunakan kredensial dan kanal milik pemilik.
