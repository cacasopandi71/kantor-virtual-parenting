# Keamanan Dashboard Kantor Virtual Parenting

## Keputusan akses
- Halaman utama `/` adalah situs publik.
- Dashboard CEO berada di `/ceo` dan hanya boleh diakses oleh satu akun Google yang ditetapkan melalui environment variable `CEO_GOOGLE_EMAIL`.
- Status operasional disajikan melalui `/ceo/status`, bukan sebagai aset statis.
- Vercel SSO tetap aktif untuk seluruh deployment sampai pengaturan produksi diubah secara terpisah setelah uji penerimaan.

## Implementasi autentikasi
- OAuth 2.0 Authorization Code Flow dengan Google OpenID Connect.
- PKCE S256, state, nonce, verifikasi tanda tangan ID token melalui Google JWKS, validasi issuer, audience, waktu token, email_verified, dan allowlist CEO.
- Sesi ditandatangani HMAC-SHA256, disimpan pada cookie HttpOnly, Secure, SameSite=Lax, dengan masa berlaku 8 jam.
- Tidak ada pendaftaran publik atau akses berbasis domain Google umum.
- Semua handler dashboard dan status memeriksa sesi di sisi server.

## Penyimpanan privat
- Dashboard berada di `private/ceo-dashboard.html`, bukan di output statis Vercel.
- Snapshot operasional berada di `private/status.json`.
- Workflow produksi, Publisher, dan rekonsiliasi review menulis snapshot ke lokasi privat.
- Endpoint status memakai `Cache-Control: no-store` dan mengembalikan 401 tanpa sesi CEO.
- Jangan menambahkan `private/` ke outputDirectory, jangan menyalin status ke `public/`, dan jangan membuat rewrite publik ke file privat.

## Environment variables wajib (Production)
1. `GOOGLE_CLIENT_ID` — OAuth 2.0 Client ID dari Google Cloud Console.
2. `GOOGLE_CLIENT_SECRET` — OAuth 2.0 Client Secret.
3. `CEO_GOOGLE_EMAIL` — alamat Google CEO yang diizinkan, huruf kecil.
4. `AUTH_SESSION_SECRET` — rahasia acak minimal 32 byte; simpan hanya di Vercel Environment Variables.
5. `APP_BASE_URL` — `https://kantor-virtual-parenting.vercel.app` tanpa garis miring terakhir.

Google OAuth Authorized redirect URI harus tepat:
`https://kantor-virtual-parenting.vercel.app/api/auth/callback`

Jangan commit atau mengirimkan secret ke GitHub, chat, log, maupun source code. Gunakan Vercel Project Settings → Environment Variables. Batasi variable sensitif ke Production kecuali ada kebutuhan preview yang disetujui.

## Prosedur rilis
1. Pastikan semua workflow dan tes mengarah ke `private/status.json`.
2. Jalankan tes regresi Python, uji dashboard, dan pemeriksaan fungsi Node.
3. Uji deployment preview dengan SSO tetap aktif.
4. Isi environment variables dan konfigurasi OAuth pada Vercel Production.
5. Verifikasi login CEO, penolakan akun Google lain, logout, akses langsung tanpa sesi, dan 401 untuk endpoint status.
6. Pastikan `/status.json` menghasilkan 404 dan file privat tidak tersedia sebagai aset statis.
7. Hanya setelah semua bukti uji lulus, minta persetujuan pemilik untuk mengubah Vercel SSO dari All Deployments ke Off. Perubahan itu membuka halaman publik dan tidak boleh dilakukan sebelum autentikasi aplikasi terverifikasi.

## Batas operasional
- Jangan mengubah kanal YouTube, approval Google Drive, secrets pipeline, jadwal produksi, atau Publisher.
- Persetujuan video tetap bersumber dari Google Drive.
- Upload YouTube tetap PRIVATE; publikasi dilakukan manual oleh pemilik.
