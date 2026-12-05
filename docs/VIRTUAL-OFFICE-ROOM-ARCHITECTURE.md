# Arsitektur Ruang Kantor Virtual Albiruni Studio

Status: rancangan implementasi bertahap  
Basis: `feat/realistic-3d-office-balanced` (PR #79)  
Cabang pekerjaan: `feat/department-room-layout`

## Tujuan

Mengembangkan satu kantor 3D menjadi gedung kantor dengan ruang-ruang yang secara visual dan fungsional terpisah. Setiap departemen memiliki batas ruang yang terbaca, pintu/akses, identitas, pencahayaan, furnitur, dan fokus kamera sendiri. Ruang harus terasa nyaman, terang, rapi, dan realistis tanpa mengorbankan performa Android.

## Prinsip arsitektur

1. **Ruang sungguhan, bukan hanya preset kamera.** Setiap entri navigasi harus menunjuk ke zona dengan geometri lantai, dinding/sekat, bukaan pintu, dan isi ruang yang konsisten.
2. **Satu gedung, sirkulasi jelas.** Lobby menjadi orientasi awal; koridor utama menghubungkan area kerja, ruang rapat, fasilitas, dan area terbatas.
3. **Kenyamanan visual.** Palet warna hangat-netral, kayu, kaca buram/bening secara terukur, tanaman, pencahayaan berlapis, akustik, serta ruang gerak yang cukup.
4. **Privasi berdasarkan akses.** Ruang CEO dan server diberi penanda akses terbatas. Data publik hanya menampilkan ringkasan aktivitas yang memang sudah diizinkan endpoint publik.
5. **Kompatibel dengan perangkat menengah.** Geometri modular, material/tekstur bersama, batas pixel ratio, shadow map konservatif, tidak ada lampu dinamis per meja, serta hentikan render ketika tab tidak aktif.
6. **Aksesibilitas.** Semua ruang dapat dipilih lewat tombol, label fokus, dan tur kamera; kontrol keyboard/fokus terlihat; hormati reduced motion.

## Denah ruang yang dituju

| Zona | Ruang | Karakter dan kebutuhan |
|---|---|---|
| Publik | Lobby / resepsionis | Vestibul kaca tersendiri setelah pintu utama, meja resepsionis, tanaman, signage, akses terkendali ke area kerja |
| Eksekutif | Ruang CEO | Meja eksekutif, sofa tamu, layar ringkasan; akses khusus |
| Departemen | Riset & pengembangan | Meja riset, rak referensi, papan ide, meja diskusi |
| Departemen | Produksi konten | Workstation editing, area rekaman terisolasi akustik, kamera/audio |
| Departemen | Quality Control | Meja review, layar pemeriksaan, papan status, area persetujuan |
| Kolaborasi | Ruang rapat | Meja konferensi, layar presentasi, kursi, akses dari koridor |
| Dukungan | Arsip & administrasi | Lemari arsip, meja administrasi, penyimpanan tertata |
| Fasilitas | Pantry & lounge | Pantry, meja kecil, sofa, air minum, suasana santai |
| Fasilitas | Musholla | Ruang ibadah tenang, sajadah, tempat wudu yang terpisah dan bersih |
| Infrastruktur | Ruang server | Rak server, pendingin, pintu terkendali, tanpa informasi rahasia di tampilan publik |
| Outdoor | Taman / courtyard | Tanaman, jalur pejalan kaki, bangku dan pencahayaan alami |

## Tata letak dan sirkulasi

- Gunakan lobby sebagai titik masuk dan koridor utama sebagai tulang punggung sirkulasi.
- Pisahkan tiga departemen inti (Riset, Produksi, Quality Control) dengan dinding/sekat kaca dan pintu yang terlihat, bukan hanya perbedaan label.
- Lobby berada di sisi pintu masuk utama; partisi dan pintu internal memisahkannya dari area kerja QC. Kamera dan tur menyediakan fokus Lobi.
- Karpet QC berhenti di batas partisi lobby; meja resepsionis ditempatkan di sisi kanan vestibul agar jalur masuk tetap terbuka.
- Ruang produksi memiliki sub-zona rekaman dengan material akustik; ruang editing tetap memiliki workstation.
- Ruang rapat ditempatkan dekat koridor agar tidak perlu melewati area kerja privat.
- Pantry/lounge dan musholla berada pada zona fasilitas yang mudah dijangkau tetapi tidak menjadi jalur potong ruang kerja.
- Ruang server dan ruang CEO berada pada zona terbatas dengan visual akses yang jelas.
- Pastikan bukaan pintu, lebar koridor, dan jarak antarfurnitur tidak saling bertabrakan.

## Tahapan implementasi

### Tahap 1 — Denah modular dan pemisahan ruang
- Buat definisi zona terpusat: ID, nama, batas koordinat, kamera, tingkat akses, serta daftar furnitur.
- Bentuk vestibul lobby dengan partisi, bukaan pintu, penanda lantai, dan titik fokus kamera.
- Bangun lantai, dinding, sekat kaca, kusen, pintu, dan koridor modular.
- Pindahkan workstation ke zona departemen yang tepat; hindari furnitur menembus dinding.
- Pertahankan navigasi yang sudah ada melalui pemetaan ID ruang yang konsisten.

### Tahap 2 — Interior dan suasana
- Terapkan material PBR ringan: kayu, kaca, kain, logam, karpet, dan dinding.
- Tambahkan furnitur ergonomis, tanaman, dekorasi yang tidak berlebihan, dan pencahayaan hangat.
- Beri identitas visual tiap departemen melalui aksen warna dan signage yang konsisten.

### Tahap 3 — Aktivitas dan karakter
- Tempatkan avatar berdasarkan peran/departemen, bukan susunan meja global.
- Sinkronkan indikator aktivitas yang diizinkan; status tidak tersedia tetap netral.
- Tambahkan animasi yang sesuai konteks ruang tanpa mengganggu navigasi.

### Tahap 4 — Optimasi dan verifikasi
- Terapkan LOD/instancing bila pengukuran menunjukkan kebutuhan.
- Uji viewport kecil, pixel ratio, konsumsi memori, frame rate, resize, WebGL context loss, dan reduced motion.
- Uji navigasi seluruh ruang, fokus kamera, pintu/koridor, dan tab tidak aktif.
- Ambil bukti visual desktop dan Android pada perangkat nyata atau emulasi yang dinyatakan jelas.

## Kriteria penerimaan

- [x] Lobby publik memiliki vestibul kaca terpisah, akses internal, finishing lantai khusus, meja resepsionis, signage, dan fokus kamera/tur tersendiri.
- [ ] Tata letak lobby dan seluruh furnitur telah lolos pemeriksaan visual WebGL desktop dan Android.
- [ ] Lobby, CEO, Riset, Produksi, QC, Rapat, Arsip, Pantry/Lounge, Musholla, Server, dan Taman memiliki zona visual yang dapat dibedakan.
- [ ] Riset, Produksi, dan QC benar-benar terpisah secara fisik dengan dinding/sekat dan akses pintu.
- [ ] Koridor menghubungkan ruang tanpa memotong meja atau furnitur.
- [ ] Tiap tombol navigasi membawa kamera ke ruang yang benar dan status `aria-pressed` konsisten.
- [ ] Tur kamera dapat dijeda, dilanjutkan, dan dihentikan oleh navigasi manual.
- [ ] Ruang CEO/server tidak membocorkan data privat melalui endpoint atau UI publik.
- [ ] Rendering tetap berjalan pada WebGL yang didukung dan menampilkan pesan fallback yang jelas jika gagal.
- [ ] Pengaturan kualitas mobile tidak memaksa resolusi tinggi atau shadow mahal.
- [ ] Tes yang ada tetap lulus; tes baru mencakup pemetaan zona, navigasi, dan aksesibilitas.
- [ ] Tidak ada perubahan domain, konfigurasi autentikasi, atau hak akses produksi dalam pekerjaan visual ini.

## Catatan integrasi

PR #79 sudah menyediakan Three.js renderer, avatar, workstation, beberapa batas kaca, navigasi ruang, dan tur kamera. Namun, keberadaan tombol fokus belum membuktikan bahwa semua departemen sudah menjadi ruang tertutup yang lengkap. Implementasi harus memperbaiki geometri dan penempatan furnitur pada scene yang sebenarnya, bukan sekadar menambah tombol atau mengganti label.

Jangan merge ke `main` atau deploy produksi sebelum pemeriksaan diff, tes otomatis, dan verifikasi visual desktop/Android selesai.
