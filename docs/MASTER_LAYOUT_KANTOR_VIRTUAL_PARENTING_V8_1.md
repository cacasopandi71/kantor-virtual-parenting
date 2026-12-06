# Master Layout — Kantor Virtual Parenting v8.1
## Modern Natural Smart Office

**Status:** rancangan implementasi bertahap pada PR #99  
**Prinsip:** ruang lapang, alur kerja terbaca, interior hangat, dan performa 3D tetap ringan.

## 1. Struktur kawasan

Kantor dipertahankan sebagai kampus kerja dengan enam suite departemen mengelilingi area inti. Ruang pendukung tetap berada di area inti agar tidak mengganggu alur produksi.

| Zona | Fungsi | Elemen wajib |
|---|---|---|
| Direksi & Koordinasi | keputusan, pengarahan, evaluasi | meja eksekutif, layar KPI, meja rapat kecil |
| Riset & Editorial | riset topik dan naskah | workstation riset, referensi, papan editorial |
| Studio Visual & Audio | produksi visual dan suara | kamera, mikrofon, panel akustik, lampu studio |
| Quality & Lisensi | pemeriksaan fakta, mutu, hak pakai | checklist, layar review, panel lisensi |
| Editing & Arsip | penyuntingan dan penyimpanan | workstation editing, timeline, rak arsip |
| Publikasi & Analitik | distribusi dan pengukuran | YouTube Publisher, kalender, dashboard analitik |

## 2. Alur sirkulasi

1. Tamu masuk melalui Lobi & Resepsionis.
2. Koridor inti menghubungkan lobi, ruang rapat, pantry, dan akses ke area kerja.
3. Enam suite departemen tetap memiliki identitas dan navigasi kamera masing-masing.
4. Area server dipisahkan dari area publik dan tidak menampilkan informasi privat.
5. Area istirahat berada di sisi taman/kafe; musholla tetap tenang dan terpisah dari studio.

Jalur utama harus tetap bebas dari meja, kursi, tanaman besar, dan dekorasi yang menghalangi avatar atau kamera.

## 3. Bahasa desain interior

- **Palet:** ivory, sage, kayu oak/natural, aksen metal gelap, dan kaca transparan.
- **Lantai:** warna netral dengan aksen halus per departemen; hindari pola ramai.
- **Dinding/partisi:** kaca dengan rangka tipis; panel kayu hanya sebagai aksen.
- **Pencahayaan:** cahaya alami, panel lampu hangat di suite, lampu gantung di kafe.
- **Tanaman:** planter kecil di sudut ruang dan planter besar di area transisi.
- **Furnitur:** meja ergonomis, kursi kerja, lounge sederhana, meja rapat ringkas.
- **Signage:** nama ruang konsisten dengan navigasi; tidak ada label lama/duplikat.

## 4. Kriteria fungsi tiap ruang

- Direksi: dashboard yang dapat dibaca dari kamera dekat, bukan dekorasi layar generik.
- Riset: dokumen, referensi, dan ringkasan editorial.
- Studio: perangkat produksi dan perlakuan akustik yang terlihat.
- Quality: checklist dan panel status pemeriksaan.
- Editing: timeline dan panel arsip.
- Publikasi: publisher dan analitik dengan status yang tetap berasal dari API, bukan simulasi.

## 5. Karyawan dan aktivitas

- Posisi duduk harus sejajar dengan kursi, meja, keyboard, dan monitor.
- Animasi mengetik ringan hanya menjadi gerak visual; status operasional tetap bersumber dari telemetry.
- Perpindahan antar-ruang harus mengikuti jalur yang tidak menembus furnitur atau dinding.
- Status unknown tidak boleh disamakan dengan pekerjaan terverifikasi.
- Animasi menghormati prefers-reduced-motion.

## 6. Batas performa dan keamanan

- Utamakan geometri sederhana dan material bersama.
- Hindari menambah point light per meja atau tekstur eksternal.
- Pastikan mobile tetap stabil pada lebar 320–390 px.
- Jangan menambahkan data privat karyawan pada halaman kantor publik.
- Tidak mengubah pipeline produksi, Publisher YouTube, autentikasi, dashboard CEO, Drive Bridge, atau target production Vercel.

## 7. Tahapan penerapan

1. Tata ruang, sirkulasi, signage, dan pencahayaan departemen.
2. Furnitur fasilitas pendukung: lounge, pantry/kafe, lobi, rapat, musholla, taman.
3. Perangkat khas studio dan departemen.
4. Animasi berjalan dan interaksi objek dengan pemeriksaan tabrakan.
5. Optimasi render desktop/mobile dan inspeksi visual pemilik.

## 8. Kriteria penerimaan

- Enam ruang konsisten antara geometri, label, dan navigasi.
- Tidak ada furnitur penting yang memblokir pintu atau jalur.
- Ruang pendukung memiliki fungsi dan posisi yang jelas.
- Tidak ada regresi status aktivitas, autentikasi CEO, atau Publisher.
- Render WebGL dan layout mobile lulus pengujian.
- Perubahan belum masuk production sampai mendapat persetujuan pemilik.
