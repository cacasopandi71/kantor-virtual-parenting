# Runbook Migrasi Produksi Neon — Kantor Virtual Albiruni

Status: DRAFT — audit dan persiapan saja; bukan otorisasi eksekusi.
Nama internal Neon: Kantor Virtual Albituni.
Neon project ID: `restless-paper-61950052`.
Vercel project: `kantor-virtual-parenting`.
URL produksi yang wajib dipertahankan: https://kantor-virtual-parenting.vercel.app/
Branch kerja: `feat/neon-queue-repository-v1`; PR #72 tetap terbuka dan belum di-merge.

## 1. Kondisi terverifikasi pada 2026-12-04

### Vercel dan situs
- Proyek Vercel yang terhubung ke repository yang benar: `prj_HMzcJkfIwRF9OcZmlpkwJZcwqOKn`.
- Domain `kantor-virtual-parenting.vercel.app` terverifikasi pada proyek tersebut.
- Situs publik, halaman login, dan halaman kantor virtual merespons HTTP 200.
- Endpoint status CEO tanpa sesi merespons 401; perilaku ini diharapkan.
- Deployment produksi saat audit berasal dari branch `main`, commit `bddae3ff95d8ce8a73a207acd6cd7a68fc5d861c`.
- Vercel Hobby sebelumnya menolak deployment karena batas deployment harian (HTTP 402). Periksa kuota saat aktivasi; jangan membuat deployment uji yang tidak perlu.

### Neon
- Project `restless-paper-61950052`, region `aws-ap-southeast-1`, PostgreSQL 18.
- Branch `production` siap tetapi belum memiliki tabel aplikasi QueueRepository di schema `public`; hanya schema/tabel Neon Auth yang terlihat.
- Branch `production` belum dilindungi (branch protection off).
- Neon Auth produksi sudah ada tetapi belum aman untuk dipakai: trusted origins kosong, email/password sign-up masih aktif, Google provider belum memiliki client ID yang terbaca pada konfigurasi.
- Object Storage produksi aktif dengan bucket privat `uploads`; jangan mengasumsikan bucket ini aman dipakai untuk artefak pipeline sebelum tujuan/pemilikannya diverifikasi.
- Bucket `kvp-staging-artifacts` privat hanya pada branch staging.
- Branch staging telah memiliki QueueRepository v1 dan komponen staging outbox; migration 0001 sudah diterapkan di staging dengan persetujuan sebelumnya. Migration 0002 tetap draft dan belum diterapkan.

### Integrasi aplikasi
- QueueRepository adapter, worker lease/fencing, outbox worker, artifact adapter, Drive handoff processor, verifier HMAC, dan mirror keputusan CEO tersedia pada branch fitur.
- `pipeline/orchestrator.py` saat ini tidak memanggil QueueRepository; orkestrasi produksi lama belum dipindahkan ke runtime antrean Neon.
- `pipeline/staging_outbox_runtime.py` secara eksplisit hanya mengizinkan staging dan mematok hostname staging. Ini harus tetap demikian; jangan mengubahnya menjadi worker produksi.
- `api/ceo-approve.mjs` masih menggunakan sesi CEO lama dan melakukan rangkaian GitHub manifest HMAC -> Drive Bridge -> Publisher dispatch. Otoritas persetujuan tetap GitHub manifest HMAC; Neon hanya mirror immutable dan bukan otoritas publikasi.
- PR #72 belum di-merge. Seluruh workflow CI terkait commit `c4d4fd83abd003357573184838b73dfb61ad07bd` telah selesai sukses.

## 2. Prinsip keselamatan

1. GitHub manifest HMAC tetap satu-satunya catatan otoritatif keputusan CEO untuk tahap awal migrasi.
2. Neon menyimpan antrean, lease, outbox, dan mirror audit; status Neon tidak boleh menjadi izin publikasi mandiri.
3. Publisher YouTube tetap memverifikasi HMAC dan keterikatan ID/checksum paket secara independen.
4. Preview tidak boleh memakai kredensial/endpoint Neon produksi.
5. Jangan mengunggah artefak ke Drive atau menerbitkan ke YouTube selama smoke test.
6. Jangan menghapus atau mengubah sumber data lama sebelum rekonsiliasi dan backup tervalidasi.
7. Jangan mengubah URL produksi yang sudah ditetapkan.

## 3. Gerbang sebelum aktivasi produksi

Setiap langkah di bawah yang mengubah resource produksi memerlukan persetujuan eksekusi terpisah.

### Gate A — persiapan tanpa mutasi
- [x] Verifikasi proyek, branch, region, domain, dan kondisi schema Neon.
- [x] Verifikasi workflow CI dan PR #72.
- [x] Verifikasi nama environment variable Vercel tanpa membaca nilai rahasia.
- [ ] Finalisasi integrasi worker per-job yang resumable dengan orchestrator.
- [ ] Finalisasi integrasi durable outbox tanpa menyalakan Drive side effect.
- [ ] Finalisasi endpoint/API mirror CEO yang tidak menggantikan sumber HMAC.
- [ ] Tambahkan tes kontrak caller lama vs QueueRepository baru.
- [ ] Dokumentasikan rekonsiliasi/migrasi data dari sumber lama; jangan mengasumsikan database kosong berarti seluruh data sistem kosong.

### Gate B — proteksi dan persiapan Neon production
Memerlukan persetujuan terpisah:
- Aktifkan branch protection untuk branch `production`.
- Ambil/validasi restore point atau backup dan prosedur pemulihan.
- Tinjau checksum file migration dan urutan migrasi.
- Jalankan migration 0001 pada branch production hanya setelah persetujuan eksplisit.
- Jalankan migration 0002 hanya setelah review keamanan final dan persetujuan eksplisit terpisah.
- Verifikasi schema_migrations, constraint, index, function, dan tabel pascamigrasi dengan query read-only.

### Gate C — Neon Auth production
Memerlukan persetujuan terpisah:
- Set trusted origin persis `https://kantor-virtual-parenting.vercel.app`.
- Matikan localhost untuk production.
- Nonaktifkan email/password signup dan public sign-up.
- Konfigurasikan Google OAuth production dengan credential yang dimasukkan melalui secret manager/console; jangan mengirim secret lewat chat.
- Terapkan allowlist CEO server-side untuk akun yang sudah ditetapkan pemilik.
- Uji akun CEO yang diizinkan dan akun Google lain yang harus ditolak.
- Rencanakan pencabutan sesi lama dan rollback sebelum mengganti autentikasi endpoint produksi.

### Gate D — storage dan runtime
Memerlukan persetujuan terpisah:
- Putuskan bucket produksi privat khusus (disarankan nama `kvp-production-artifacts`) setelah audit penggunaan bucket `uploads`.
- Buat kredensial S3 yang terbatas pada bucket/branch produksi; jangan salin kredensial staging.
- Tambahkan environment variables produksi hanya setelah endpoint dan bucket final diverifikasi. Variabel Neon yang ada saat ini hanya Preview; jangan mengaktifkan produksi dengan nilai staging.
- Deploy worker produksi hanya setelah ada runtime composition terpisah yang mematok endpoint produksi dan diuji tanpa Drive/YouTube.
- Atur observability, retry, dead-letter/reconciliation, serta prosedur stop-worker.

### Gate E — rilis
Memerlukan persetujuan terpisah:
- Review dan merge PR yang telah lulus CI.
- Pastikan kuota Vercel tersedia sebelum deployment.
- Deploy satu kali ke proyek Vercel yang sama; jangan membuat proyek baru.
- Verifikasi alias `kantor-virtual-parenting.vercel.app` tetap menunjuk ke deployment baru.
- Smoke test read-only dan synthetic queue tanpa upload Drive/YouTube.
- Aktifkan Drive handoff setelah smoke test dan persetujuan khusus.
- Aktifkan Publisher hanya melalui jalur CEO yang sudah ada dan setelah rekonsiliasi.

## 4. Variabel Vercel yang teramati

Daftar ini hanya nama dan target; nilai rahasia tidak dibaca.
- Production memiliki variabel legacy untuk Google OAuth, sesi CEO, GitHub manifest, HMAC, dan Drive Bridge.
- Preview branch fitur memiliki variabel storage S3 dan URL Neon Auth staging.
- Production belum memiliki variabel koneksi database Neon, endpoint Neon Auth production, atau konfigurasi bucket Neon produksi.
- Jangan menambahkan `NEON_DATABASE_URL`, kredensial S3, atau URL Neon Auth produksi sebelum branch/bucket/provider final dan migrasi disetujui.
- Variabel `BLOB_READ_WRITE_TOKEN` masih digunakan lintas environment; evaluasi penghapusan baru setelah seluruh konsumen Blob lama dipetakan dan migrasi data selesai.

## 5. Kriteria selesai / siap digunakan

Migrasi baru boleh dinyatakan selesai jika:
- [ ] Integrasi worker antrean dan orchestrator per-job sudah berjalan di staging dengan tes restart/retry/fencing.
- [ ] Outbox dapat pulih dari crash dan tidak menggandakan handoff.
- [ ] Keputusan CEO diverifikasi dari manifest GitHub HMAC dan mirror Neon idempotent.
- [ ] Publisher tetap menolak keputusan tanpa HMAC valid.
- [ ] Production schema sesuai checksum migration dan lolos smoke test.
- [ ] Neon Auth production hanya menerima CEO allowlisted.
- [ ] Bucket produksi privat, akses minimal, checksum artefak tervalidasi.
- [ ] Vercel production menggunakan endpoint/credential produksi, bukan staging.
- [ ] URL produksi tetap sama dan smoke test publik/CEO lulus.
- [ ] Rollback telah diuji/didokumentasikan; tidak ada data lama yang hilang.

## 6. Status tindakan

Tidak ada SQL production yang dijalankan, tidak ada perubahan Neon Auth production, tidak ada bucket produksi baru, tidak ada upload Drive aktual, tidak ada Publisher/YouTube dispatch, tidak ada merge PR, dan tidak ada deployment production dalam audit ini.
