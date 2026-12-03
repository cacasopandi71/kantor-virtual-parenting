# Kredensial khusus pemindahan persetujuan Drive

## Tujuan

Operasi `approve_and_move_pair` adalah operasi sensitif yang hanya boleh dipanggil oleh endpoint CEO di Vercel Production. Kredensial umum `DRIVE_BRIDGE_SECRET` tetap digunakan oleh GitHub Actions untuk health check, baca metadata, upload ke `Menunggu-Review`, dan unduhan. Kredensial umum tersebut tidak lagi mengotorisasi pemindahan ke `Disetujui`.

## Konfigurasi yang diperlukan sebelum aktivasi

Buat satu nilai acak baru dengan panjang minimal 32 byte. Jangan gunakan ulang `DRIVE_BRIDGE_SECRET`, `CEO_APPROVAL_SIGNING_SECRET`, atau kredensial lain.

Simpan nilai yang sama pada dua tempat berikut:

1. Google Apps Script Project Settings → Script Properties:
   - Key: `DRIVE_BRIDGE_APPROVAL_SECRET`
   - Value: nilai acak baru.
2. Vercel Project → Settings → Environment Variables:
   - Key: `DRIVE_BRIDGE_APPROVAL_SECRET`
   - Value: nilai acak yang sama.
   - Environment: Production saja.

Jangan tambahkan variabel ini ke GitHub Actions, GitHub repository variables, atau GitHub Actions secrets. Jangan menaruh nilainya di source code, log, atau dokumen.

## Urutan aktivasi yang aman

1. Tinjau dan merge PR ini setelah seluruh pemeriksaan CI lulus.
2. Tambahkan Script Property dan Vercel Production Environment Variable di atas. Jangan menyalin nilainya ke chat.
3. Deploy Apps Script Bridge sebagai versi baru setelah Script Property tersedia.
4. Deploy Vercel Production setelah environment variable tersedia.
5. Jalankan hanya workflow Drive Bridge Health Check untuk memastikan jalur umum tetap sehat. Health check tidak menguji atau memanggil operasi pemindahan.
6. Pastikan tombol CEO hanya bekerja di Production. Pengujian persetujuan/pemindahan aktual memerlukan paket uji yang disetujui secara eksplisit; jangan gunakan paket produksi hanya untuk menguji konfigurasi.

## Batas keamanan

- Apps Script memilih secret berdasarkan `action`: `approve_and_move_pair` memerlukan `DRIVE_BRIDGE_APPROVAL_SECRET`; operasi lainnya menggunakan `DRIVE_BRIDGE_SECRET`.
- Apps Script menolak `DRIVE_BRIDGE_APPROVAL_SECRET` yang panjangnya kurang dari 32 byte; endpoint CEO menerapkan batas yang sama sebelum memanggil Bridge.
- Endpoint CEO memerlukan `DRIVE_BRIDGE_APPROVAL_SECRET` dan menandatangani payload pemindahan dengan secret khusus tersebut setelah memvalidasi sesi CEO dan tanda tangan approval.
- GitHub Publisher tetap memiliki kredensial umum untuk membaca/unduh dan tidak dapat menandatangani operasi pemindahan.
- Operasi pemindahan tetap memvalidasi ID paket, pasangan file, folder asal, nama, MIME, status manifest, SHA-256, dan lokasi akhir.
- `canAddChildren` tetap merupakan metadata kapabilitas akun yang menjalankan Apps Script. Nilai itu bukan bukti hak tulis Publisher dan tidak lagi dipakai sebagai preflight Publisher.
- PR ini tidak mengubah izin folder Drive atau melakukan operasi file.
