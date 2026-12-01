# Skema `status.json` versi 2

Letakkan `status.json` di folder `public/`, sejajar dengan `index.html`. Halaman membacanya setiap 30 detik. Contoh lengkap ada di `status.example.json`.

**Perubahan yang tidak kompatibel:** dasbor v2 menolak file versi 1.

## Aturan dasar

1. Setiap file adalah **potret lengkap**. Tidak ada nilai lama yang dipertahankan dari file sebelumnya. Layanan yang tidak ada ditampilkan "Tidak diketahui"; agen, catatan, dan tautan yang tidak ada menjadi kosong.
2. File dibuat oleh **satu skrip** (`tools/status_tool.py build`) dari manifes video. Tahap lain tidak menulis `status.json` langsung.
3. `status.json` hanya untuk tampilan. Publisher **tidak boleh** membacanya sebagai izin unggah.

## Bidang

Pemeriksa (`status_tool.py validate`) lebih ketat daripada dasbor. Kolom "Wajib" berlaku untuk pemeriksa.

| Bidang | Wajib | Keterangan |
|---|---|---|
| `schema_version` | ya | Angka `2`. |
| `updated_at` | ya | ISO-8601 lengkap dengan zona (`Z` atau `+07:00`). Tidak boleh lebih dari 5 menit di masa depan. |
| `next_run_at` | ya | Jadwal run berikutnya, format sama, setelah `updated_at`. |
| `summary.waiting_total` | ya | Jumlah seluruh video yang menunggu review, termasuk yang tidak muat di `videos`. |
| `services.<id>.state` | ya, untuk ke-16 layanan | `ok`, `limited`, `down`, `nokey`, `unknown`. |
| `services.<id>.used` | tidak | 0 sampai 1, atau `null` jika tidak diketahui. |
| `services.<id>.note` | tidak | Catatan singkat. |
| `agents` | ya (boleh `{}`) | Kunci memakai id agen. |
| `agents.<id>.state` | tidak | `working`, `idle`, `waiting`, `error`. Jika tidak ada, diturunkan dari video. |
| `agents.<id>.note` | tidak | Tampil di kartu karyawan. |
| `videos` | ya (boleh `[]`) | Maksimal 24, id unik. |
| `videos[].id`, `title`, `stage`, `status`, `updated_at` | ya | Lihat tabel status di bawah. |
| `videos[].note`, `url` | tidak | `url` hanya `https` ke `drive.google.com` atau `docs.google.com`. |
| `links.review_folder` | tidak | Aturan tautan sama. |

## Id yang dikenali

- **Layanan:** `groq`, `cerebras`, `mistral`, `gemini`, `openrouter`, `cloudflare`, `cf_flux`, `pollinations`, `edge_tts`, `gemini_tts`, `local_tts`, `pexels`, `pixabay`, `drive`, `yt_upload`, `yt_analytics`
- **Agen dan tahap, sesuai urutan alur:** `manajer`, `peneliti`, `penulis`, `penjaga`, `sutradara`, `lisensi`, `pengisi_suara`, `editor`, `arsip`, `ceo`, `publisher`, `analis`

Lisensi footage dan musik diperiksa **sebelum** suara dan editing. Pemeriksaan akhir atas video jadi dilakukan sebelum Arsip mengirimnya ke review. Pemeriksaan akhir ini bagian dari pipeline dan belum dibuat dalam paket ini.

## Status video

| `status` | Arti | Tahap yang diizinkan |
|---|---|---|
| `ok` | Berjalan | semua* |
| `error` | Gagal | semua* |
| `waiting` | Menunggu review | `ceo` |
| `approved` | Disetujui, menunggu unggah | `publisher` |
| `rejected` | Ditolak | `ceo`, `arsip` |
| `scheduled` | Terjadwal | `publisher` |
| `published` | Tayang | `publisher`, `analis` |
| `unknown` | Tidak diketahui | semua* |

\* Di manifes, tahap `publisher` dan `analis` selalu membutuhkan catatan persetujuan, apa pun statusnya.

Dasbor mengubah status yang tidak dikenal menjadi `unknown`. Pemeriksa menolaknya. Dasbor tidak memeriksa pasangan status dan tahap; itu tugas pemeriksa.

## Lencana

| Lencana | Kapan muncul |
|---|---|
| **DEMO** | Belum ada `status.json` yang bisa diambil. Data adalah simulasi. |
| **LANGSUNG** | File valid dan jadwal berikutnya belum terlewat lebih dari 2 jam. |
| **KEDALUWARSA** | Sudah lewat `next_run_at` ditambah 2 jam (`GRACE_MS`). |
| **TERPUTUS** | Pernah memuat file valid, tetapi pengambilan terakhir gagal. |
| **TIDAK VALID** | File terambil, tetapi ditolak. Alasannya tampil di lencana. |

Saat file ditolak:
- Jika belum pernah ada file valid, simulasi dihapus, layanan menjadi "Tidak diketahui", dan daftar video dikosongkan.
- Jika pernah ada, data valid terakhir tetap tampil dengan tanda TIDAK VALID.
- File dengan `updated_at` lebih lama dari data yang sudah dimuat juga ditolak.

Dasbor menolak file jika: JSON rusak, versi bukan 2, waktu tidak valid, atau `services`, `agents`, `videos` tidak ada.

**Batasan:** LANGSUNG tidak membuktikan pipeline sehat. Jika run berhenti di tengah jalan, lencana tetap LANGSUNG sampai jadwal berikutnya terlewat. Kegagalan harus dilaporkan lewat status `error` dan notifikasi terpisah. `next_run_at` ditulis pipeline dan harus cocok dengan cron.

## Manifes video (masukan skrip)

Satu file JSON per video. Contoh ada di `contoh/manifests/`.

| Bidang | Kapan dibutuhkan |
|---|---|
| `id`, `title`, `stage`, `status`, `updated_at` | selalu |
| `note`, `url` | opsional |
| `video.file_id`, `video.sha256` | status `waiting`, `rejected`, dan tahap `publisher` atau `analis` |
| `approval.decision`, `file_id`, `sha256`, `decided_at`, `decided_by` | tahap `publisher` atau `analis` (`approved`), dan status `rejected` |
| `approval.reason` | status `rejected` |
| `youtube_id` | status `published` |
| `archived: true` | sembunyikan dari dasbor tanpa menghapus riwayat |

`approval` dan checksum tidak disalin ke `status.json`. Judul, catatan, dan tautan Drive **ikut terbit**, jadi jangan isi catatan dengan data sensitif dan batasi akses ke dasbor.

Catatan agen `arsip` dan `ceo` dihitung otomatis dari manifes dan menimpa isi `run.json`. Catatan agen lain dan status layanan berasal dari `run.json`; pipeline bertanggung jawab menjaganya konsisten.

Jika satu manifes tidak lolos, `build` gagal dan `status.json` lama tidak diubah. Lencana baru berubah menjadi KEDALUWARSA setelah jadwal terlewat, jadi kegagalan `build` perlu notifikasi.

## Pintu persetujuan

- Hanya pemilik kanal yang menyetujui atau menolak. Arsip hanya membaca keputusan itu.
- Keputusan terikat pada `file_id` dan `sha256`. Jika video berubah, tinjau ulang.
- Pemeriksaan skrip hanya menguji **konsistensi catatan**. Siapa pun yang bisa mengubah manifes bisa memalsukannya.
- Publisher harus: mengambil keputusan dari Google Drive, menghitung ulang checksum file yang akan diunggah, mengunggah sebagai `private`, memverifikasi status unggahan, mencegah unggahan ganda, dan merekonsiliasi status publikasi manual dari YouTube.

## Tombol di dasbor

Dasbor hanya membuka tautan Drive dan tidak mencatat keputusan. Tombol **Review (N)** menghitung video berstatus `waiting` di tahap `ceo`, atau `summary.waiting_total` jika lebih besar. Jika menunggu lebih dari 24 video, sisanya dilihat lewat folder antrean.

## Pemakaian

```bash
python tools/status_tool.py build --manifests contoh/manifests --run contoh/run.json --out status.json
python tools/status_tool.py validate status.json
```

Membutuhkan Python 3.11 atau lebih baru, tanpa paket tambahan. Waktu di `contoh/run.json` bersifat tetap: setelah `next_run_at` lewat, `build` akan menolaknya sampai nilainya diperbarui. `status.example.json` berisi tautan dan checksum pengganti, bukan data asli.

Contoh jadwal ada di `contoh/workflow-status.yml`. Pengambilan manifes dan penerbitan file masih harus dilengkapi.


## Perlindungan akses dashboard CEO

`public/` adalah direktori output statis Vercel. Karena `public/status.json` memuat status operasional dan tautan Google Drive, direktori ini **bukan data publik**. Project Vercel wajib mengaktifkan **Vercel Authentication (SSO Protection) dengan cakupan `All Deployments`** (`ssoProtection.deploymentType = all`). Cakupan ini harus melindungi production, preview, URL deployment, dan custom domains. Jangan membuat bypass link atau menonaktifkan perlindungan untuk URL mana pun.

Akses diberikan hanya kepada akun CEO/pemilik yang menjadi anggota project/team Vercel. Periksa keanggotaan team secara berkala; setiap anggota team yang memiliki akses dapat melewati autentikasi. `X-Robots-Tag: noindex` hanya mencegah pengindeksan mesin pencari dan **bukan** mekanisme kontrol akses.

Sebelum rilis, verifikasi pengaturan project melalui Vercel API/dashboard dan uji URL produksi serta preview dalam sesi browser tanpa autentikasi. Permintaan harus ditolak atau diarahkan ke autentikasi. Jangan menganggap dashboard aman hanya karena halaman utama tidak menampilkan tautan secara langsung.


## Pembaruan status setelah review dan publikasi

Workflow rekonsiliasi dan Publisher menjalankan `tools/refresh_status.py` setelah perubahan manifes. Skrip membangun ulang snapshot dari seluruh manifes aktif, tidak menyalin checksum atau data approval, dan menetapkan pemeriksaan Publisher berikutnya 15 menit setelah snapshot dibuat. Status dashboard tetap merupakan proyeksi baca-saja; keputusan CEO hanya berasal dari Google Drive.
