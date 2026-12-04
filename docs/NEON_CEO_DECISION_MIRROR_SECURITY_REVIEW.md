# Kontrak Mirror Keputusan CEO ke Neon — Review Keamanan

Status: **rancangan / belum diimplementasikan**  
Cakupan: branch `feat/neon-queue-repository-v1`; dokumentasi saja.  
Larangan: tidak menjalankan SQL, tidak mengubah endpoint produksi, tidak menghubungi Drive, tidak mengubah alur Publisher, tidak merge/deploy.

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

## 2. Ketidaksesuaian otoritas yang harus diselesaikan

Keputusan arsitektur sebelumnya menyatakan Google Drive tetap menjadi sumber otoritatif keputusan CEO dan Neon hanya menjadi mirror immutable. Namun, implementasi yang ditemukan saat ini membuat keputusan melalui endpoint CEO, menyimpan catatan bertanda tangan ke GitHub manifest, dan kemudian memindahkan file Drive.

Sebelum adapter mirror dibuat, pemilik sistem harus menetapkan secara eksplisit apakah:
- **A.** catatan keputusan bertanda tangan HMAC yang dibuat endpoint CEO dan disimpan pada GitHub manifest adalah bukti sumber yang otoritatif, sedangkan Drive menyimpan pasangan artefak; atau
- **B.** terdapat catatan keputusan otoritatif tersendiri di Google Drive/Drive Bridge yang belum tercermin pada kode endpoint saat ini.

Jangan menyimpulkan bahwa perpindahan file ke folder Disetujui adalah bukti keputusan. Kode `pipeline/review.py` secara eksplisit menonaktifkan persetujuan berdasarkan lokasi folder.

## 3. Kontrak mirror (verifier awal telah dibuat; persistensi Neon belum diimplementasikan)

Langkah berikutnya adalah operasi khusus `mirror_ceo_decision(source_receipt)`; jangan gunakan `decide_ceo()` sebagai pintu masuk integrasi. Verifier saat ini hanya menghasilkan receipt tervalidasi; belum menulis ke Neon.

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

## 4. Perubahan yang dibutuhkan setelah otoritas dipastikan

1. Definisikan tipe receipt dan verifier yang menggunakan format HMAC yang benar-benar diterbitkan endpoint CEO.
2. Tambahkan metode mirror khusus dan deprecate/guard `decide_ceo()` agar tidak bisa dipanggil oleh jalur runtime.
3. Rancang migration berikutnya untuk source decision ID, source timestamp, idempotency key, source evidence hash, dan metadata verifier. Migration hanya berupa file di repository sampai ada persetujuan SQL terpisah.
4. Tambahkan tes replay identik, konflik idempotency, source ID duplikat, tanda tangan salah, actor tidak sah, timestamp invalid, package mismatch, serta larangan Neon mengotorisasi Publisher.
5. Uji hanya dengan fixture/fake dan PostgreSQL lokal/CI. Jangan memanggil endpoint produksi, Drive, atau YouTube.

## 5. Status dan batas eksekusi

- Migration 0001 sudah diterapkan ke branch Neon `staging` berdasarkan persetujuan eksplisit sebelumnya.
- Tidak ada migration tambahan yang disetujui.
- Tidak ada keputusan CEO nyata yang dimirror.
- Tidak ada perubahan pada production auth, Drive, Publisher, atau deployment.
- Implementasi mirror belum aman dimulai sampai sumber keputusan otoritatif pada bagian 2 dipastikan.
