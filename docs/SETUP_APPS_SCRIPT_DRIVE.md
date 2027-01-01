# Setup Google Apps Script Drive Bridge (satu Gmail pribadi)

## 1. Buat Apps Script
1. Login ke Gmail utama pemilik Drive.
2. Buka https://script.google.com/ dan buat project `Kantor Virtual Drive Bridge`.
3. Salin `apps-script/drive-bridge/Code.gs` ke editor Apps Script.
4. Buka Project Settings, aktifkan `Show "appsscript.json" manifest file`, lalu ganti manifest dengan file `appsscript.json` pada paket ini.
5. Simpan project. Pastikan Google Drive API aktif pada project Google Cloud yang terkait dengan Apps Script.

## 2. Isi Script Properties
Di Apps Script: Project Settings → Script Properties → Add script property. Tambahkan:
- `DRIVE_BRIDGE_SECRET`: rahasia acak minimal 32 byte (jangan gunakan password Gmail).
- `FOLDER_MENUNGGU`: ID folder Menunggu-Review.
- `FOLDER_DISETUJUI`: ID folder Disetujui.
- `FOLDER_DITOLAK`: ID folder Ditolak.

Buat secret acak di PowerShell:
```powershell
py -c "import secrets; print(secrets.token_urlsafe(48))"
```
Salin nilainya langsung ke Script Properties dan GitHub Secret; jangan kirim ke chat atau commit.

## 3. Otorisasi dan deploy
1. Jalankan fungsi `doPost` tidak perlu secara manual; pilih Deploy → New deployment → Web app.
2. Execute as: **Me** (akun Gmail utama).
3. Who has access: **Anyone**. Endpoint publik ini hanya menerima permintaan bertanda HMAC, timestamp, dan nonce; rahasia tidak boleh dibagikan.
4. Deploy, setujui izin Drive yang diminta, lalu salin URL Web app yang berakhir `/exec`.
5. Jika mengubah Code.gs, buat deployment version baru (Deploy → Manage deployments → Edit → New version).

> Karena endpoint harus dapat dipanggil GitHub-hosted runner tanpa login Google interaktif, akses web app perlu Anyone. Lindungi dengan HMAC, rahasia panjang, validasi timestamp/nonce, dan jangan pernah menambahkan operasi umum seperti move/copy/delete. Rotasi secret jika dicurigai bocor.

## 4. GitHub settings (repository main)
Settings → Secrets and variables → Actions:
- Repository Variable `DRIVE_BRIDGE_URL` = URL `/exec` Apps Script.
- Repository Secret `DRIVE_BRIDGE_SECRET` = nilai rahasia yang sama dengan Script Property.

Tidak perlu `GOOGLE_SERVICE_ACCOUNT_JSON`. Jangan masukkan OAuth refresh token atau private key Service Account.

## 5. Jalankan workflow tes
1. Pastikan `config/drive.json` di branch `main` memuat ID ketiga folder dan `pemilik`.
2. Buka Actions → `Uji Koneksi Google Drive` → Run workflow.
3. Pastikan branch `main`, lalu jalankan.
4. Workflow menguji health, membaca ketiga folder, mengunggah file teks kecil berawalan `__drive-test-`, memverifikasi metadata/MD5, lalu menghapus file uji.
5. Jika gagal, lihat pesan error tanpa menyalin URL sesi upload atau secret ke tempat publik.

## 6. Batas keamanan
- Bridge hanya mengizinkan upload ke `Menunggu-Review`.
- Bridge hanya membaca metadata/isi file yang berada di tiga folder allowlist.
- Tidak ada endpoint untuk memindahkan file ke `Disetujui` atau `Ditolak`; pemilik memindahkannya manual di Drive.
- `folder_bisa_ditulis()` pada adapter berarti bridge tidak mengekspos operasi tulis keputusan. Itu bukan bukti identitas manusia di log Google.
- Sesi upload resumable bersifat bearer URL sementara; jangan mencetaknya ke log.
- Apps Script memiliki batas kuota dan waktu eksekusi. Adapter mengambil unduhan dalam potongan 256 KiB. Uji dengan file kecil dahulu sebelum video besar.
- Untuk akun satu Gmail, pemilik dan Apps Script tetap satu identitas Google. HMAC membatasi operasi yang diekspos, tetapi kompromi akun Gmail/Apps Script tetap berisiko tinggi.
