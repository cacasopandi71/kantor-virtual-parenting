# Daftar periksa audit YouTube API

Ini daftar persiapan, bukan salinan formulir resmi. Isi dan syarat formulir audit bisa berubah, jadi
cocokkan dengan dokumentasi YouTube API Services terbaru sebelum mengajukan.

Mengapa perlu: proyek API yang belum lolos audit umumnya membuat video yang diunggah lewat API terkunci
`private`. Selama menunggu, alur review kita tetap berfungsi karena semua unggahan memang private.

## Siapkan sebelum mengajukan
- [ ] Proyek Google Cloud khusus kanal ini, dengan layar persetujuan OAuth yang lengkap (nama, email, kebijakan privasi).
- [ ] Halaman **kebijakan privasi** dan **ketentuan layanan** yang bisa dibuka publik (bisa halaman statis di Vercel).
- [ ] Penjelasan kasus pemakaian: satu kanal milik sendiri, unggahan otomatis hanya setelah persetujuan manusia
      lewat Drive, unggah sebagai private, tidak ada data pengguna lain yang dikumpulkan.
- [ ] Daftar scope yang diminta dan alasannya: `youtube.upload` (unggah) dan `youtube.readonly` (cek status dan cari unggahan terputus). Minta serendah mungkin.
- [ ] Video demonstrasi alur: video masuk Menunggu-Review, pemilik memindahkan ke Disetujui, Publisher mengunggah private.
- [ ] Penjelasan penyimpanan token: refresh token hanya di GitHub Secrets, tidak di repo atau log.
- [ ] Rencana kuota: berapa video per hari, dan pengecekan biaya kuota per unggahan di dokumentasi resmi saat ini.

## Periksa kebijakan kanal (di luar audit API)
- [ ] Kebijakan monetisasi tentang konten yang diproduksi massal atau tidak orisinal (cek istilah dan syarat terbaru).
- [ ] Aturan pengungkapan konten sintetis atau hasil AI, termasuk suara TTS dan gambar AI, dan apakah kanal Anda wajib menandainya.
- [ ] Pengaturan "dibuat untuk anak": konten ini ditujukan untuk orang tua, bukan anak. Keputusan akhir ada pada pemilik kanal, dan kebijakan kanal anak bisa berdampak besar; pastikan sebelum unggahan pertama (bawaan kode: `untuk_anak=False`).
- [ ] Atribusi footage Pixabay / Mixkit sudah masuk deskripsi (otomatis lewat `production.credits`).
