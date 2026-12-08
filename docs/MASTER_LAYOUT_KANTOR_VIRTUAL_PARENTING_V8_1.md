# Master Layout — Kantor Virtual Parenting v8.1
## Modern Natural Smart Office

**Status:** rancangan implementasi bertahap pada PR #99  
**Prinsip:** ruang lapang, alur kerja terbaca, interior hangat, dan performa 3D tetap ringan.

## 1. Struktur kawasan

Gedung terdiri dari tiga lantai dalam ruang dan satu rooftop terbuka. Sirkulasi antarruang dibuat ringkas, dengan koridor secukupnya untuk dua arah berjalan tanpa membentuk aula kosong. Kolam renang dan taman bunga ditempatkan di lantai paling atas tanpa atap.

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
2. Fasilitas pendukung: lounge, pantry/kafe, lobi, ruang rapat besar, musholla, rooftop pool dan taman bunga.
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


## 9. Revisi gedung bertingkat dan rooftop terbuka
- Lantai 1: lobby, resepsionis, fasilitas publik dan ruang rapat besar.
- Lantai 2: lima departemen operasional.
- Lantai 3: ruang kerja CEO privat dan lounge tamu/rekan bisnis.
- Lantai 4: rooftop tanpa atap, kolam renang, deck berjemur, lounge, planter, pohon peneduh, dan taman bunga dengan beberapa variasi warna.
- Pagar kaca rooftop menjadi pengaman perimeter; tidak ada pelat plafon atau atap di atas rooftop.
- Lift dan tangga visual diperpanjang hingga lantai 4.
- Koridor antarruang dibuat ringkas dan tidak menghabiskan area sebagai lorong lebar.
- Lima suite operasional diperluas menjadi sekitar 10,8 × 8,8 m agar meja, kursi, dan ruang gerak lebih proporsional.
- Atrium tengah berukuran sekitar 9 × 11 m menembus pelat lantai dua, tiga, dan rooftop; lantai dasar diberi focal point tanaman, railing kaca di setiap tepi void, serta bukaan atas untuk cahaya alami.
- Pelat lantai dan paving rooftop disegmentasi mengelilingi void atrium; jangan menutupnya dengan plafon atau atap.
- Kamera dan tur menyediakan navigasi langsung ke lantai 4 dan taman rooftop.

## 10. Penyempurnaan realisme dan performa visual
- Detail lampu plafon, planter sudut, dan inlay ambang pintu mengikuti elevasi lantai masing-masing; tidak boleh muncul di lantai dasar untuk ruang yang berada di lantai 2 atau 3.
- Bunga rooftop menggunakan `THREE.InstancedMesh` per kelompok material agar jumlah draw call tetap rendah meskipun taman tampak rimbun.
- Geometri berulang memakai material dan bentuk bersama bila memungkinkan.
- Pencahayaan hangat tetap menjadi aksen; cahaya siang dan warna material tidak boleh berubah menjadi kuning berlebihan.
- Pemeriksaan visual wajib memastikan tanaman, furnitur, lampu, dan signage tidak melayang, menembus lantai, atau menghalangi pintu.
- Bayangan real-time penuh tidak diaktifkan secara global sebelum uji performa Android; kualitas kontak bayangan harus ditingkatkan tanpa mengorbankan frame rate.
- Model GLB tetap tahap validasi terpisah: periksa skala, orientasi, rig, animasi, material, fallback prosedural, dan beban unduh sebelum integrasi.


## 11. Revisi denah departemen: dua sayap kompak menghadap atrium
- Lima suite operasional di lantai 2 disusun rapat dalam dua sayap kiri/kanan atrium, bukan tersebar mengelilingi lorong kosong.
- Setiap sayap memakai tiga modul ruang dengan kedalaman 8,8 m dan jarak antarruang sekitar 0,2 m; batas antardepartemen berupa dinding/partisi kaca.
- Pintu setiap suite menghadap ke atrium sebagai ruang orientasi bersama. Bukaan lama di sisi depan ditutup kembali dengan partisi kaca sehingga tidak ada pintu ganda atau akses yang mengarah ke celah antarruang.
- Suite CEO berada di lantai 3 pada sayap barat; pintu suite juga menghadap ke atrium.
- Hub kolaborasi dan pusat cetak versi lama dihapus dari lantai 2 agar tidak memecah susunan departemen atau menciptakan koridor lebar.
- Kafe hanya dibangun satu kali pada sisi barat lantai 1; furnitur kafe lama yang tertinggal di area tengah dihapus.
- Server, toilet, dan gudang diposisikan ulang agar tidak saling tumpang tindih. Pintu dan furnitur masing-masing berada di dalam batas ruangnya.
- Posisi workstation, avatar, kamera ruangan, pencahayaan, aksen ambang dan peralatan studio mengikuti koordinat suite terbaru.
