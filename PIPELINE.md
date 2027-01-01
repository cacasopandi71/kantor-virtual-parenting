# Pipeline Kantor Virtual Parenting — v8.1 (Pixabay + Mixkit)

## Alur produksi online

`GitHub Actions → Manajer → Peneliti → Penulis → Penjaga Fakta → Sutradara Pixabay (Mixkit manual) → Edge-TTS (Google Cloud TTS fallback) → Editor FFmpeg → QC → Google Drive Menunggu-Review`

Publisher YouTube tetap workflow terpisah. Ia hanya boleh memproses video setelah `pipeline.review` merekonsiliasi keputusan pemilik dari folder Drive Disetujui dan memverifikasi checksum. Setelah unggahan, Publisher memverifikasi status PRIVATE. Siklus terjadwal berikutnya juga membaca status YouTube untuk mendeteksi video yang sudah ditayangkan manual oleh pemilik.

## Modul utama

| Modul | Tanggung jawab |
|---|---|
| `pipeline/manajer.py` | Membuat ID job dan menghindari topik/judul yang sudah ada |
| `pipeline/peneliti.py` | Menyusun research brief hanya dari sumber yang dikurasi manusia |
| `pipeline/penulis.py` | Menghasilkan skrip JSON dan mengganti sumber model dengan entri katalog resmi |
| `pipeline/penjaga.py` | Menilai kehangatan, akurasi, kesesuaian usia, dan verdict klaim; menulis ulang bila perlu |
| `pipeline/sutradara.py` | Mencari video Pixabay, memprioritaskan potret, mencatat ID/URL/kreator, dan memakai katalog Mixkit Free License lokal bila perlu |
| `pipeline/suara.py` | Membuat narasi per adegan melalui Edge-TTS dengan Google Cloud TTS sebagai fallback |
| `pipeline/editor.py` | Merender MP4 vertikal 1080x1920, 30 fps, subtitle ASS, musik, dan loudnorm |
| `pipeline/qc.py` | Memeriksa MP4 dengan ffprobe: resolusi 1080x1920, 30 fps, durasi, dan stream audio/video |
| `pipeline/produksi.py` | Menghubungkan footage, TTS, lisensi musik, kredit, dan editor |
| `pipeline/review.py` | Mengirim hasil ke Menunggu-Review dan membaca keputusan Drive |
| `pipeline/orchestrator.py` | Menjalankan seluruh tahapan sampai Drive Menunggu-Review |
| `pipeline/publisher.py` | Mengunggah video yang sudah disetujui ke YouTube sebagai private |

## Sumber fakta

`config/sumber.json` harus diisi manual berdasarkan sumber yang benar-benar dibaca. Peneliti dan Penjaga tidak membuka web; keduanya memakai ringkasan manusia di katalog tersebut. Peneliti tidak boleh mengarang URL atau ID sumber. Penulis hanya dapat mengutip ID dari katalog dan `script_schema.py` memeriksa domain resmi IDAI/WHO/CDC.

Khusus pilar `kenapa_anak_begitu` dan `tonggak_perkembangan`, skrip wajib memiliki klaim bersumber dan rujukan profesional. Tidak ada klaim medis atau diagnosis. Untuk masalah serius, arahkan ke dokter anak atau psikolog. LLM bukan pengganti pemeriksaan manusia.

## Lisensi aset

`musik/licenses.json` harus memuat `judul`, `berkas`, `lisensi`, `atribusi`, `commercial_use`, dan `sumber_url`. `commercial_use` harus bernilai boolean `true` hanya setelah lisensi diperiksa. `credits.py` menolak musik tanpa izin komersial eksplisit atau URL lisensi HTTPS. File musik harus ada di folder `musik/`.

Klip Pixabay dan Mixkit dicatat dengan provider, ID, URL halaman, dan nama kreator. Kredit dimasukkan ke deskripsi YouTube oleh publisher.

## Penyimpanan dan concurrency

Manifes disimpan sebagai JSON di `state/manifests/`. Workflow produksi memiliki concurrency group tunggal dan `cancel-in-progress: false`, sehingga dua job produksi tidak menulis manifes bersamaan. `review.py` menulis manifes secara atomik menggunakan file sementara lalu `os.replace`.

Workflow produksi melakukan commit manifes dan `public/status.json` kembali ke branch pemicu workflow. Workflow rekonsiliasi dan Publisher juga membangun ulang `public/status.json` setelah perubahan manifes, lalu menyimpan status dashboard ke `main`. `tools/refresh_status.py` menghasilkan snapshot baca-saja dengan jadwal pemeriksaan berikutnya 15 menit. Untuk cron, branch pemicu adalah branch default GitHub. Jangan menjalankan beberapa workflow yang menulis state pada group berbeda.

## Menjalankan online

- Manual: Actions → Produksi Konten v8.1 — Pixabay + Mixkit → Run workflow.
- Terjadwal: cron 07:17 WIB, tetapi job hanya berjalan bila repository variable `ENABLE_AUTO_PRODUCTION=true`.
- GitHub menjalankan workflow `schedule` hanya dari branch default. Workflow melakukan checkout dan commit pada branch pemicu (untuk cron: branch default).
- Produksi memerlukan `GROQ_API_KEY`, `PIXABAY_API_KEY`, `DRIVE_BRIDGE_URL + DRIVE_BRIDGE_SECRET`, variable `MUSIC_ID`, serta file konfigurasi aktif.
- Fallback LLM memakai Gemini 4 Hydrogen (`gemini-4-hydrogen`) melalui `GEMINI_API_KEY`, lalu OpenRouter Free melalui `OPENROUTER_API_KEY`. Cerebras dan Mistral tetap opsional di luar rantai gratis. Tabel harga resmi mencantumkan Free Tier Standard untuk input/output teks standar tanpa grounding; Paid Tier Standard tercantum US$1,50/1 juta token input dan US$7,50/1 juta token output. Pastikan tier proyek Google AI Studio/API benar-benar gratis dan billing tidak aktif bila targetnya nol biaya; daftar model yang terlihat tidak membuktikan tier atau kuota akun. Konten Free Tier dapat digunakan Google untuk peningkatan produk. Jangan kirim data pribadi anak/keluarga atau informasi sensitif. Integrasi KVP saat ini hanya mengirim teks melalui Chat Completions; multimodal dan konteks 1 juta token belum digunakan. Tanpa key, provider dilewati. Simpan semua key di GitHub Actions Secrets, bukan repository.
- Fallback suara Google Cloud memerlukan secret opsional `GOOGLE_TTS_API_KEY`; jika tidak tersedia atau gagal, sistem mencatat kegagalan provider tanpa menampilkan nilai kunci.

## Status uji Gemini 4 Hydrogen

- Konfigurasi utama sudah menunjuk `gemini-4-hydrogen` sebagai fallback pertama setelah Groq; OpenRouter Free tetap fallback kedua.
- Verifikasi pascamerge 1 Desember 2026: API key diterima dan endpoint daftar model menampilkan `gemini-4-hydrogen`, tetapi permintaan teks sintetis melalui Chat Completions menerima HTTP 503 setelah dua retry terbatas. Skenario Gemini ditandai `DEGRADED`; pengujian independen OpenRouter Free berhasil. Ini menunjukkan model terdaftar tetapi kapasitas generate belum dapat diandalkan pada saat uji.
- Pengujian ulang pada 1 Desember 2026 pukul 08:03 UTC berhasil untuk ketiga skenario: Groq `PASS`, Gemini 4 Hydrogen `PASS` (setelah satu retry HTTP 503), dan OpenRouter Free `PASS`. Kesimpulan: Gemini dapat digunakan, tetapi tetap perlakukan HTTP 503 sebagai gangguan sementara dan pertahankan retry/fallback.
- Jangan menjalankan ulang smoke test berulang kali hanya untuk mengejar respons; tunggu kapasitas pulih. Router produksi akan melanjutkan ke OpenRouter bila Gemini gagal. Belum ada konten produksi yang dibuat dalam smoke test ini.

## Status dan dasbor

`tools/status_tool.py` membangun `public/status.json` schema versi 2. Struktur status publik tetap kompatibel dengan `public/index.html` v7. Detail internal seperti skrip, klaim, checksum, dan approval tidak diterbitkan ke status publik.

## Batas implementasi v8

- Provider LLM aktif ditentukan oleh `config/pipeline.json` dan secret yang tersedia. Model Gemini fallback saat ini `gemini-4-hydrogen`; gunakan hanya untuk teks non-sensitif dan tanpa grounding. Nama model yang tidak valid, API key kosong, atau HTTP 503 akan membuat router mencoba provider berikutnya. Pengujian terakhir menemukan model terdaftar tetapi generate mengembalikan 503; status kesiapan runtime Gemini masih `DEGRADED`.
- TTS utama adalah Edge-TTS; Google Cloud Text-to-Speech menjadi fallback untuk bahasa Indonesia. Keduanya perlu lolos pemeriksaan berkas audio sebelum render.
- Pencarian footage otomatis memakai Pixabay; Mixkit hanya tersedia sebagai cadangan manual melalui katalog lokal. Ilustrasi AI belum aktif sebagai fallback.
- QC teknis tidak memverifikasi kebenaran editorial, lisensi footage secara hukum, sinkronisasi subtitle secara semantik, atau ketiadaan seluruh frame hitam. Review manusia tetap wajib.
- Pemeriksaan integrasi baca-saja telah berhasil: Drive Bridge health + metadata folder operasional; autentikasi kanal YouTube pemilik; dan respons Pixabay API. Ini memvalidasi konektivitas dasar, bukan alur produksi penuh atau upload Publisher.
- Diagnostik YouTube memeriksa ID video manifes terhadap kanal yang terautentikasi. ID yang tidak terlihat dapat berasal dari kanal YouTube lain; statusnya dilaporkan sebagai tidak terlihat pada kanal ini, bukan dianggap dihapus. Jangan unggah ulang atau mengubah privasi hanya berdasarkan hasil tersebut.

## Pixabay dan Mixkit

Pixabay Video API memakai endpoint `https://pixabay.com/api/videos/`. Hasil pencarian wajib di-cache 24 jam dan penggunaan API tidak boleh berupa kueri otomatis berlebihan atau unduhan massal. Pipeline memilih klip potret bila tersedia; bila tidak, FFmpeg melakukan crop ke 9:16.

Mixkit bukan API fallback otomatis. Operator mengunduh klip yang berlabel **Free License**, menyimpannya pada `assets/mixkit/`, dan mendaftarkannya di `config/mixkit_fallback.json`. Sistem hanya memakai file lokal dengan `commercial_use: true`, URL halaman Mixkit, nama kreator, dan lisensi yang bukan Restricted License.

## Akses dashboard dan identitas kanal

- Dashboard produksi dilindungi Vercel SSO untuk seluruh deployment.
- Pemilik mengonfirmasi bahwa hanya anggota tim Vercel yang berwenang yang memiliki akses SSO. Keanggotaan tim adalah kontrol akses operasional dan tidak digantikan oleh halaman login JavaScript di dashboard.
- Kanal YouTube yang digunakan untuk autentikasi Publisher adalah kanal pemilik yang dikonfigurasi pada kredensial OAuth. Video yang berada pada kanal YouTube berbeda tidak harus dapat dibaca melalui kanal OAuth ini.
- Video "Bermain Peran 5 Menit: Tingkatkan Kosakata Si Kecil" telah dikonfirmasi pemilik berada di kanal berbeda. Karena itu, tidak terlihatnya ID video tersebut pada kanal terautentikasi bukan anomali kanal utama.

## Sinkronisasi publikasi manual

- Publisher terjadwal membaca keputusan CEO dari Google Drive, memverifikasi file dan checksum, lalu mengunggah video yang disetujui sebagai `PRIVATE`.
- Setelah proses unggah, langkah sinkronisasi membaca status video dari YouTube Data API. Langkah ini tidak mengubah privacy status dan tidak memanggil operasi publikasi.
- Jika pemilik mengubah video menjadi `PUBLIC` secara manual melalui YouTube Studio, siklus Publisher berikutnya mencatat manifes sebagai `published`.
- Rekonsiliasi review manual maupun otomatis membangun ulang dashboard sehingga status persetujuan tidak menunggu produksi video berikutnya.
- Jika status YouTube tidak dapat diverifikasi atau nilainya bukan `private`/ `public` yang dikenal, proses berhenti atau menandai error; sistem tidak mengubah privasi video.

## Keamanan unduhan footage dan QC akhir

- URL halaman Pixabay harus menggunakan HTTPS dan host tepat `pixabay.com`; URL berkas video harus menggunakan HTTPS dari `cdn.pixabay.com`.
- Redirect unduhan juga diperiksa. Unduhan jarak jauh yang keluar dari CDN HTTPS Pixabay ditolak; aset Mixkit hanya disalin dari katalog lokal di `assets/mixkit/`.
- URL halaman dan URL lisensi Mixkit harus menggunakan HTTPS pada host Mixkit yang diizinkan.
- QC akhir memeriksa resolusi 1080x1920, frame rate 30 fps (toleransi 0,05 fps), durasi, serta keberadaan stream audio dan video.
- Pemeriksaan ini mengurangi risiko URL sumber yang tidak tepercaya dan file render yang salah spesifikasi. Ia tidak menggantikan pemeriksaan lisensi hukum, isi editorial, atau peninjauan manusia.


## Pengamanan Publisher dan identitas kanal

- Workflow Publisher manual hanya menjalankan simulasi. Job unggah terjadwal mensyaratkan `KVP_PUBLISHER_AUTOMATION_ARMED=true` dan hanya berjalan dari branch `main`.
- `YT_EXPECTED_CHANNEL_ID` adalah repository variable wajib. Sebelum pencarian ref, pemeriksaan status, atau upload, klien membandingkan ID kanal OAuth dengan ID tujuan yang ditetapkan. Identitas kosong, berbeda, atau ambigu menghentikan proses.
- Jangan mengisi ID kanal berdasarkan perkiraan. Pemilik harus memverifikasi ID kanal tujuan dari akun/YouTube Studio yang benar.
- Video tetap diunggah dengan `privacyStatus=private`; `publishAt` ditolak. Publikasi dilakukan manual oleh pemilik di YouTube Studio.
- Drive folder `Disetujui` tetap menjadi sumber persetujuan; Publisher memeriksa lokasi berkas dan checksum sebelum proses upload.
- Jangan aktifkan `KVP_PUBLISHER_AUTOMATION_ARMED` hanya karena CI atau smoke test lulus. Aktivasi memerlukan persetujuan operasional eksplisit.
