# Kontrak Mirror Keputusan CEO ke Neon — Review Keamanan

Status: **verifier dan adapter mirror telah diimplementasikan pada branch; validasi CI sedang berjalan**  
Cakupan: branch `feat/neon-queue-repository-v1`; migration 0002 hanya draft repository.  
Larangan: tidak menjalankan SQL tambahan pada Neon, tidak mengubah endpoint produksi, tidak menghubungi Drive, tidak mengubah alur Publisher, tidak merge/deploy.

## 1. Temuan dari implementasi saat ini

### Sumber persetujuan pada kode

`api/ceo-approve.mjs` melakukan hal-hal berikut:

1. Memvalidasi same-origin, hanya mengizinkan `VERCEL_ENV=production`, dan memvalidasi sesi CEO melalui `auth.session(req)`.
2. Membentuk event persetujuan yang berisi `content_id`, `decision`, `decided_at`, `decided_by`, `file_id`, `manifest_file_id`, `method`, dan `sha256`.
3. Menandatangani event dengan `CEO_APPROVAL_SIGNING_SECRET` (HMAC-SHA256).
4. Menyimpan catatan bertanda tangan tersebut ke `state/manifests/<content_id>.json` pada branch `main` melalui GitHub Contents API.
5. Memindahkan pasangan file melalui Drive Bridge, lalu mengirim workflow dispatch Publisher.

`pipeline/publisher.py` memverifikasi tanda tangan HMAC dan mengikat persetujuan pada ID video, ID manifest Drive, serta SHA-256 sebelum publikasi. Alur ini harus tetap menjadi satu-satunya gerbang publikasi yang berlaku.

### Kontrak Neon saat ini tidak cukup

`QueueRepository.decide_ceo()` menerima `approved`, `actor_id`, `decision_id`, dan `reason` secara langsung. Metode tersebut tidak memvalidasi tanda tangan HMAC, bukti sesi CEO, sumber keputusan, atau checksum paket.

Tabel `production_ceo_decisions` pada migration 0001 hanya menyimpan `decision_id`, `batch_id`, `job_id`, `actor_id`, `approved`, `reason`, dan `decided_at`. Tidak ada kolom yang secara eksplisit menyimpan identitas keputusan sumber, waktu sumber, idempotency key, atau hash bukti sumber.

Karena itu, metode `decide_ceo()` tidak boleh dipakai oleh runtime integrasi untuk meniru atau menggantikan keputusan CEO. SQL smoke test sebelumnya hanya menguji perilaku tabel dan transisi status; itu bukan bukti bahwa keputusan CEO telah diverifikasi.

## 2. Otoritas keputusan telah ditetapkan

Pemilik sistem memilih **A pada 2026-12-04**: catatan keputusan HMAC yang dibuat endpoint CEO setelah autentikasi sesi dan disimpan pada GitHub manifest di branch `main` adalah sumber keputusan otoritatif. Google Drive menyimpan pasangan artefak dan lokasi review/approved. Lokasi folder Drive bukan bukti persetujuan.

Neon hanya menyimpan mirror immutable untuk koordinasi/audit. Mirror tidak memberi izin publikasi. Publisher YouTube tetap memverifikasi HMAC dan keterikatan paket secara independen. Kode `pipeline/review.py` tetap tidak menganggap lokasi folder sebagai persetujuan.

## 3. Implementasi verifier dan mirror

`pipeline/ceo_decision_mirror.py` memverifikasi HMAC dengan format kanonis yang sama dengan `api/ceo-approve.mjs`, allowlist CEO, status/stage manifest, timestamp timezone-aware, serta ikatan ID video, ID manifest Drive, dan SHA-256 paket.

`QueueRepository.mirror_ceo_decision(batch_id, job_id, manifest)` memverifikasi manifest di sisi server sebelum transaksi database, mensyaratkan `content_id == job_id` dan status job `waiting_ceo`, lalu menulis keputusan, mengubah status job, dan membuat audit event dalam satu transaksi. Replay receipt identik mengembalikan hasil yang sama. Konflik identitas/idempotency ditolak. Metode lama `decide_ceo()` tetap fail-closed dengan `SOURCE_RECEIPT_REQUIRED`.

Caller runtime wajib menggunakan `QueueRepository.mirror_ceo_decision_from_github(batch_id, job_id)`. Entry point ini memanggil `pipeline/github_manifest.py`, yang mematok repository `cacasopandi71/kantor-virtual-parenting`, branch `main`, path `state/manifests/<content_id>.json`, HTTPS GitHub API, dan validasi blob/path/manifest ID. Browser tidak dapat memasok URL, repository, branch, atau body manifest. Helper yang menerima objek manifest diturunkan menjadi private. Konfigurasi runtime memerlukan `GITHUB_ACTIONS_TOKEN`, `CEO_APPROVAL_SIGNING_SECRET`, dan `CEO_APPROVAL_CEO_EMAIL`.

Migration `migrations/neon/0002_ceo_decision_source_mirror.sql` menambahkan kolom bukti sumber, unique index, dan constraint. Migration ini **belum dijalankan** pada Neon atau database lain selain PostgreSQL ephemeral CI.

Receipt wajib membawa dan diverifikasi di sisi server:
- identitas keputusan sumber yang stabil dan unik;
- ID konten, batch, dan job yang saling cocok;
- keputusan approved/rejected;
- identitas CEO hasil autentikasi server, bukan klaim browser;
- timestamp keputusan sumber yang tervalidasi;
- idempotency key stabil;
- ID video dan ID manifest Drive;
- SHA-256 paket yang disetujui;
- metode/sumber keputusan;
- bukti HMAC atau bukti kriptografis yang diverifikasi dengan secret yang hanya tersedia di server.

Jangan menerima receipt hanya karena field-field tersebut ada. Verifier harus memvalidasi tanda tangan/bukti terhadap format kanonis yang sama dengan penerbitnya dan menolak field duplikat, hilang, atau tidak konsisten.

### Idempotensi dan konflik

- Unique constraint harus melindungi identitas keputusan sumber dan idempotency key.
- Replay dengan receipt dan hash bukti identik harus mengembalikan hasil mirror yang sama tanpa membuat keputusan kedua.
- Identitas sumber yang sama dengan payload berbeda harus ditolak sebagai konflik.
- Satu job tidak boleh memiliki dua keputusan sumber yang saling bertentangan.
- Receipt tanpa bukti terverifikasi, actor yang bukan CEO yang diizinkan, timestamp tidak valid, atau hash paket yang tidak cocok harus ditolak.
- Record mirror bersifat append-only. Koreksi dilakukan melalui peristiwa koreksi baru yang dapat diaudit, bukan UPDATE/DELETE.
- Neon hanya menyimpan mirror untuk koordinasi/audit. Status `approved` di Neon tidak boleh menjadi otorisasi mandiri untuk memanggil YouTube.

## 4. Validasi tersisa

1. Pastikan CI menjalankan migration 0001 + 0002 pada PostgreSQL ephemeral dan seluruh acceptance tests lulus.
2. Tambahkan/selesaikan pengujian konflik unique source ID/idempotency lintas job, serta bukti bahwa mirror Neon tidak pernah dipakai sebagai gerbang Publisher.
3. Loader server-side GitHub manifest sudah dibuat dan entry point mirror khusus menggunakannya. Adapter belum dihubungkan ke orchestrator/worker; pengambilan manifest dan mirror belum dijadwalkan/diaktifkan secara otomatis.
4. Setelah review dan persetujuan terpisah, migration 0002 dapat dipertimbangkan untuk Neon staging. Persetujuan implementasi kode tidak dianggap persetujuan menjalankan SQL.

## 5. Status dan batas eksekusi

- Migration 0001 sudah diterapkan ke branch Neon `staging` berdasarkan persetujuan eksplisit sebelumnya.
- Migration 0002 hanya tersedia sebagai file draft; tidak ada SQL tambahan yang dijalankan pada Neon.
- Tidak ada keputusan CEO nyata yang dimirror.
- Tidak ada perubahan pada production auth, Drive, Publisher, atau deployment.
- CI acceptance PostgreSQL lokal/ephemeral masih harus dipastikan selesai pada commit terbaru.
- QueueRepository belum dihubungkan ke orchestrator/worker; metode mirror ini belum menjadi jalur produksi.
