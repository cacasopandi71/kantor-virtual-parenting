# Keamanan Dashboard Kantor Virtual Parenting

## Keputusan akses
Dashboard dan seluruh informasi operasional hanya untuk CEO/pemilik. Dashboard tidak boleh dapat dibuka oleh publik.

## Kontrol hosting yang diwajibkan
- Platform: Vercel project `kantor-virtual-parenting`.
- Aktifkan Vercel Authentication / SSO Protection.
- Atur cakupan `All Deployments` (`ssoProtection.deploymentType = all`).
- Jangan membuat shareable bypass link, alias protection override, atau jalur publik alternatif.
- Pastikan keanggotaan team Vercel hanya mencakup CEO/pemilik dan personel yang secara eksplisit diotorisasi.
- Terapkan perlindungan untuk URL produksi, URL deployment unik, URL preview, dan custom domain.

## Data yang dilindungi
`public/status.json` adalah file status operasional yang dikonsumsi oleh `public/index.html`. File ini dapat memuat status pipeline, judul video, catatan, ID video internal, dan tautan Google Drive. Karena itu, nama folder `public` hanya menunjukkan direktori aset statis, bukan izin untuk mengakses datanya secara publik. Seluruh deployment harus berada di balik Vercel Authentication.

## Batas keamanan
- Header `X-Robots-Tag: noindex, nofollow` bukan kontrol akses.
- Menyembunyikan tombol atau tautan di JavaScript bukan kontrol akses.
- Jangan menyalin `status.json` ke layanan hosting publik lain.
- Jangan mengirim tautan bypass autentikasi dalam chat, log, dokumentasi, atau commit.
- Google Drive tetap menjadi sumber kebenaran persetujuan CEO. Dashboard hanya menampilkan status dan tautan; dashboard bukan pemberi persetujuan.
- Upload YouTube harus tetap `PRIVATE`; publikasi dilakukan manual oleh pemilik melalui YouTube Studio. Jangan mengaktifkan publikasi otomatis atau `publishAt`.

## Pemeriksaan sebelum deployment
1. Periksa Vercel project: SSO Protection aktif dengan cakupan `all`.
2. Pastikan daftar anggota team hanya berisi CEO/pemilik atau orang yang diotorisasi.
3. Uji domain produksi tanpa login: akses harus ditolak atau diarahkan ke autentikasi.
4. Uji URL preview dan URL deployment unik tanpa login: akses harus ditolak atau diarahkan ke autentikasi.
5. Login dengan akun CEO dan pastikan dashboard serta data status dapat dibaca.
6. Jalankan seluruh unit test dan workflow pemeriksaan yang tidak melakukan produksi atau unggah YouTube.
7. Jangan merge/deploy perubahan yang menyebabkan akses publik atau mengubah aturan approval/publikasi.
