# Kantor Virtual Parenting ID — v8.1 (Pixabay + Mixkit)

Repositori ini mengembangkan kantor virtual produksi YouTube Shorts parenting berbahasa Indonesia. Halaman publik disajikan dari folder `public/`; dashboard CEO dan status operasional disajikan melalui Vercel Functions yang memverifikasi sesi Google CEO. Eksekusi pipeline online dijalankan oleh GitHub Actions pada branch tempat workflow dijalankan (untuk jadwal, branch default GitHub).

## Kemampuan yang tersedia

- Situs publik tersedia di `/`; dashboard privat CEO tersedia di `/ceo` setelah login Google.
- Snapshot operasional disimpan di `private/status.json` dan hanya dapat dibaca melalui endpoint yang memverifikasi sesi CEO.
- Penulis skrip, Penjaga Fakta, Sutradara Pixabay (Mixkit manual sebagai cadangan), Edge-TTS, Editor FFmpeg, Google Drive review, dan Publisher YouTube berada di `pipeline/`.
- v8 menambahkan Peneliti, Manajer job, pemeriksaan teknis MP4, dan orkestrator `pipeline.orchestrator`.
- Workflow `Produksi Konten v8.1 — Pixabay + Mixkit` dapat dijalankan manual. Jadwal harian 07:17 WIB hanya aktif jika repository variable `ENABLE_AUTO_PRODUCTION` disetel ke `true`.
- Hasil video dikirim ke folder Google Drive Menunggu-Review. Publisher YouTube tidak dijalankan oleh workflow produksi.

## Persiapan satu kali di branch produksi yang dipilih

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
- `GROQ_API_KEY` — provider LLM utama.
- `GEMINI_API_KEY` — fallback LLM pertama, dikonfigurasi ke `gemini-4-hydrogen`.
- `OPENROUTER_API_KEY` — fallback kedua; konfigurasi dikunci ke `openrouter/free` dan menolak model berbayar.
- `PIXABAY_API_KEY`
- `DRIVE_BRIDGE_URL + DRIVE_BRIDGE_SECRET` (isi JSON service account sebagai satu secret).
- `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN` — OAuth YouTube untuk Publisher; jangan pernah tampilkan atau commit nilainya.
- Opsional LLM non-gratis/percobaan: `CEREBRAS_API_KEY`, `MISTRAL_API_KEY`. Keduanya tidak termasuk rantai otomatis gratis.
- Opsional TTS fallback: `GOOGLE_TTS_API_KEY`.

**Variables**
- `MUSIC_ID`: ID musik yang ada di `musik/licenses.json`.
- `ENABLE_AUTO_PRODUCTION`: isi `true` hanya setelah pengujian manual berhasil.
- `YT_EXPECTED_CHANNEL_ID`: ID kanal YouTube tujuan yang harus sama persis dengan kanal dari OAuth. Wajib sebelum Publisher dapat mengunggah atau menyinkronkan video.
- `KVP_PUBLISHER_AUTOMATION_ARMED`: sakelar khusus untuk jadwal Publisher; biarkan tidak disetel atau `false` sampai pemilik secara eksplisit menyetujui aktivasi otomatis.

Nama model di `config/pipeline.json` harus sesuai model yang tersedia di akun penyedia. Provider yang masih bernilai `GANTI` otomatis dilewati.

## Kebijakan provider LLM gratis

- Rantai otomatis: Groq sebagai primary, Gemini sebagai fallback pertama, lalu OpenRouter Free sebagai fallback kedua.
- Gemini 4 Hydrogen (`gemini-4-hydrogen`) tercantum memiliki Free Tier Standard untuk input/output teks standar tanpa grounding; harga Paid Tier Standard yang tercantum adalah US$1,50/1 juta token input dan US$7,50/1 juta token output. Pastikan proyek Google AI Studio/API benar-benar menggunakan tier gratis dan billing tidak aktif bila targetnya nol biaya; model yang terdaftar pada endpoint tidak membuktikan tier atau batas kuota akun. Kuota, rate limit, dan kapasitas dapat berubah. Konten Free Tier dapat digunakan Google untuk peningkatan produk. Jangan kirim data pribadi anak/keluarga, identitas, catatan kesehatan, atau informasi sensitif. Integrasi KVP saat ini hanya mengirim teks melalui Chat Completions; kemampuan multimodal dan konteks 1 juta token belum digunakan oleh pipeline.
- Cerebras saat ini memberikan kredit percobaan satu kali, bukan kuota API gratis permanen; setelah kredit habis/kedaluwarsa, akses berhenti kecuali pengguna memilih pembelian kredit.
- Mistral Free mode tidak mencakup API inference gratis; API memerlukan paket yang mencakup API atau pay-as-you-go.
- OpenRouter Free diaktifkan sebagai fallback kedua menggunakan alias `openrouter/free`. Adapter menolak konfigurasi model OpenRouter berbayar sebelum mengirim permintaan. Ketersediaan model dan kuota gratis dapat berubah; perlakukan sebagai cadangan, bukan kapasitas produksi terjamin.
- Jangan menganggap batas gratis sebagai kapasitas produksi terjamin. Pantau kuota dan hentikan proses dengan aman jika provider utama dan fallback gagal.

## Publisher YouTube dan identitas kanal

- Workflow Publisher terpisah dari workflow produksi. Pemicu manual `workflow_dispatch` hanya menjalankan simulasi dan tidak mengunggah video.
- Jadwal Publisher setiap 15 menit hanya dapat menjalankan rekonsiliasi dan unggah jika repository variable `KVP_PUBLISHER_AUTOMATION_ARMED=true`. Jangan aktifkan tanpa persetujuan eksplisit pemilik.
- Sebelum Publisher bekerja, repository variable `YT_EXPECTED_CHANNEL_ID` wajib diisi dengan ID kanal tujuan yang benar. Publisher membandingkannya dengan kanal yang dikembalikan OAuth dan berhenti jika tidak cocok, tidak ditemukan, atau identitas kanal ambigu.
- Jangan menebak ID kanal dari nama atau URL video. Pastikan ID kanal tujuan melalui YouTube Studio/akun pemilik yang memang akan menerima video.
- Video yang diunggah tetap `PRIVATE`; tidak menggunakan `publishAt`. Pemilik memeriksa hasil dan menayangkannya sendiri melalui YouTube Studio.
- Persetujuan CEO tetap dilakukan dengan memindahkan file di Google Drive ke folder `Disetujui`; Publisher memeriksa lokasi file dan checksum sebelum unggah.

## Menjalankan produksi online

1. Pastikan workflow dan konfigurasi berada pada branch yang ingin digunakan (misalnya `main`).
2. Buka GitHub → Actions → **Produksi Konten v8** → Run workflow.
3. Isi `topik` dan `pilar`, atau kosongkan agar Peneliti memilih berdasarkan katalog sumber.
4. Isi usia sasaran, lalu jalankan.
5. Workflow menjalankan tes, riset, penulisan, pemeriksaan fakta, pencarian footage, TTS, FFmpeg, QC, lalu mengirim MP4 ke Drive Menunggu-Review.
6. Manifes dan `private/status.json` disimpan kembali ke branch pemicu workflow. Jika branch itu `main` dan terhubung ke Vercel Production Branch, pembaruan dashboard dapat langsung ter-deploy ke produksi.
7. Periksa hasil video dan semua metadata secara manual di Drive. Pindahkan ke Disetujui hanya setelah review manusia.

Jadwal otomatis harian tersedia pada 07:17 WIB, tetapi sengaja nonaktif sampai `ENABLE_AUTO_PRODUCTION=true`. GitHub menjalankan event cron dari branch default. Workflow menggunakan branch pemicu untuk checkout dan menyimpan hasil. Jangan aktifkan sebelum satu atau beberapa run manual berhasil.

## Uji lokal (opsional untuk pengembang)

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python tools/status_tool.py validate status.example.json
```

Untuk uji end-to-end online, gunakan GitHub Actions karena produksi membutuhkan API key, FFmpeg, dan akses Drive.

## Batasan dan pengaman

- Peneliti dan Penjaga hanya bekerja dari ringkasan sumber di `config/sumber.json`; mereka tidak membuktikan isi halaman secara independen. Pemilik harus memastikan sumber dan ringkasan benar.
- Groq menjadi LLM utama, Gemini 4 Hydrogen fallback pertama, dan OpenRouter Free fallback kedua. OpenRouter dikunci ke `openrouter/free`; Cerebras dan Mistral tetap di luar rantai otomatis. Edge-TTS menjadi TTS utama dengan Google Cloud TTS sebagai fallback. Fallback hanya aktif bila secret dan konfigurasi penyedia tersedia serta lolos pengujian.
- Jika Pixabay tidak menemukan klip dan katalog Mixkit manual tidak menyediakan cadangan, atau Edge-TTS, Drive, maupun konfigurasi musik gagal, workflow berhenti; tidak ada video yang dikirim ke review.
- QC teknis memeriksa MP4, resolusi, stream audio/video, dan durasi. QC tidak menggantikan pemeriksaan editorial manusia.
- Review Drive tetap otoritas persetujuan. Publisher YouTube tetap workflow terpisah dan mengunggah private setelah verifikasi approval dari Drive.
- Bila workflow dijalankan dari `main`, perubahan status dashboard akan ikut masuk ke branch produksi. Buat backup v7 sebelum penerapan.
- Jangan pernah menaruh API key, refresh token, service-account JSON, atau file token di repositori.
- Dashboard CEO dilindungi autentikasi Google allowlist di sisi server. Vercel SSO tetap menjadi lapisan perlindungan deployment sampai uji penerimaan selesai dan pemilik menyetujui pembukaan halaman publik.
- Diagnostik YouTube baca-saja mengautentikasi kanal pemilik lalu memeriksa maksimal 10 ID video dari manifes. ID yang tidak terlihat pada kanal terautentikasi dapat berasal dari kanal lain; kondisi itu bukan bukti video dihapus dan tidak memicu unggah ulang atau perubahan privasi.

## Struktur tambahan v8

- `pipeline/peneliti.py`: research brief berbasis katalog sumber terkurasi.
- `pipeline/manajer.py`: identitas job dan daftar topik terdahulu.
- `pipeline/qc.py`: QC teknis MP4 melalui ffprobe.
- `pipeline/orchestrator.py`: pipeline online sampai Drive Menunggu-Review.
- `.github/workflows/produksi-v8.yml`: workflow manual dan cron berpagar.

## Footage otomatis dan cadangan manual

- Sumber otomatis utama: Pixabay Video API. Tambahkan GitHub Secret `PIXABAY_API_KEY` (secret lama `PIXABAY_API_KEY` tidak diperlukan).
- Hasil pencarian Pixabay di-cache di `.cache/pixabay` selama 24 jam. Workflow memakai GitHub Actions cache agar cache dapat dipakai lintas-run. Jangan membuat pencarian massal atau mengarsipkan banyak unduhan; ambil hanya klip yang dibutuhkan untuk karya video yang sedang diproduksi.
- Pixabay menyediakan variasi ukuran video; pipeline mengutamakan klip potret bila tersedia dan akan crop sumber lanskap menjadi 9:16 melalui FFmpeg bila tidak ada.
- Cadangan manual: salin `config/mixkit_fallback.example.json` menjadi `config/mixkit_fallback.json`, unduh video Mixkit yang jelas berlabel **Free License** ke `assets/mixkit/`, lalu isi metadata dengan URL halaman item, nama kreator, lisensi, kata kunci, dan `commercial_use: true`. Item Restricted License ditolak.
- Jangan memasukkan video besar ke GitHub bila tidak diperlukan. Runner GitHub Actions hanya dapat memakai file Mixkit yang benar-benar tersedia di checkout runner; jika tidak tersedia, entri tersebut dilewati.
- Lisensi Pixabay memperbolehkan penggunaan dan modifikasi dalam karya baru, tetapi melarang distribusi konten secara standalone. Periksa hak pihak ketiga untuk wajah orang yang dapat dikenali, logo, merek, dan properti.

## Google Drive akun Gmail pribadi

Untuk koneksi satu Gmail melalui Apps Script bridge, ikuti `docs/SETUP_APPS_SCRIPT_DRIVE.md`. Jalankan workflow `Uji Koneksi Google Drive` sebelum produksi. Jangan gunakan Service Account JSON untuk My Drive pribadi.
