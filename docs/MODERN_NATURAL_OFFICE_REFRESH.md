# Modern Natural Office Refresh

## Tujuan
Meningkatkan ruang kantor 3D menjadi modern-natural tanpa mengubah kontrak data operasional, autentikasi, navigasi kamera, atau workflow produksi dan Publisher YouTube.

## Perubahan tahap pertama
- Palet visual dihangatkan ke ivory, sage, dan kayu natural.
- Menambahkan aksen slat kayu dan lampu gantung hangat di area kafe.
- Menambahkan planter keramik dan tanaman berdaun lebar sebagai transisi area.
- Mengurangi sedikit exposure renderer agar material tetap natural.
- Menambahkan variasi warna kulit dan rambut yang natural pada avatar prosedural.
- Menambahkan gerak napas halus saat idle; gerak aktivitas mengetik dan status operasional yang ada tetap dipertahankan.
- Avatar prosedural tetap menjadi fallback agar halaman tidak bergantung pada keberhasilan unduhan aset GLB.

## Batasan kompatibilitas
- Tidak mengubah endpoint `/api/public-office`, struktur snapshot, atau mapping status aktivitas.
- Tidak mengubah endpoint CEO, autentikasi, atau visibilitas data.
- Tidak mengubah pipeline produksi konten, Drive Bridge, atau Publisher YouTube.
- Tidak menghapus atau memindahkan dua aset GLB yang sudah ada.
- Tidak mengubah URL produksi dan tidak melakukan deploy langsung dari branch fitur.

## Tahap lanjutan karakter GLB
Dua file GLB yang tersedia akan diuji pada browser dengan GLTFLoader yang kompatibel dengan Three.js r128. Integrasi baru boleh menggantikan avatar prosedural setelah:
1. Ukuran, orientasi, tinggi, material, rig, dan animasi setiap model tervalidasi.
2. Model dapat dimuat secara lokal tanpa ketergantungan CDN.
3. Model tidak menyebabkan lonjakan waktu muat atau memori yang tidak wajar pada ponsel.
4. Kegagalan load otomatis kembali ke avatar prosedural.
5. Interaksi duduk/mengetik dan indikator aktivitas tetap benar.

## Checklist penerimaan
- [ ] Halaman kantor tetap dapat dibuka dan dirender.
- [ ] Navigasi seluruh kantor dan setiap ruangan tetap berfungsi.
- [ ] Tur kamera, zoom, drag, dan sentuhan tetap berfungsi.
- [ ] Ringkasan aktivitas dan status karyawan tetap berasal dari endpoint yang sama.
- [ ] Avatar tetap muncul saat aset tambahan gagal dimuat.
- [ ] Tampilan ponsel tidak mengalami overflow UI atau penurunan responsivitas.
- [ ] Jalur CEO dan workflow Publisher YouTube tidak berubah.


## Pengembangan gedung bertingkat dan ruang rapat seluruh karyawan
- Lantai 1 dipertahankan sebagai area publik dan fasilitas bersama, dengan ruang rapat utama yang diperluas, meja rapat memanjang, 13 tempat duduk (12 peran operasional termasuk CEO dan satu kursi pimpinan rapat tambahan), serta layar presentasi besar.
- Lantai 2 menampung lima suite operasional: Riset & Editorial, Studio Visual & Audio, Quality & Lisensi, Editing & Arsip, dan Publikasi & Analitik.
- Lantai 3 memiliki suite CEO terpisah, dengan ruang kerja privat dan lounge penerimaan tamu/rekan bisnis yang dipisahkan partisi kaca.
- Struktur gedung mencakup pelat lantai, fasad kaca, kolom, shaft lift, dan tangga visual antarlantai.
- Navigasi kamera dan tur menyediakan akses lantai 1, 2, dan 3.
- Posisi avatar dan workstation mengikuti elevasi lantai; mapping status operasional dan endpoint publik tidak berubah.


## Revisi tata ruang dan pembersihan geometri
- Lima departemen operasional disusun rapat dalam dua sayap di sisi kiri dan kanan atrium lantai 2. Antarruang dipisahkan partisi kaca/dinding dengan jarak sambungan sekitar 20 cm, bukan lorong lebar.
- Pintu suite diarahkan ke atrium. Bukaan lama yang tidak berfungsi ditutup dengan partisi kaca; ambang dan navigasi kamera diselaraskan dengan pintu baru.
- Suite CEO berada di lantai 3 dan tetap memiliki akses menghadap atrium.
- Hub kolaborasi dan pusat cetak lama dihapus dari denah lantai 2. Kafe dan elemen dekorasi kafe hanya tampil pada lokasi kafe yang aktif.
- Server, toilet dan gudang dipisahkan tanpa geometri tumpang tindih. Workstation, avatar, aksen lampu, planter, kamera studio, mikrofon dan softbox dipindahkan mengikuti koordinat ruang terbaru.
- Furniture lounge tambahan yang sebelumnya bertumpuk dengan ruang rapat dihapus; lounge eksekutif menggunakan furniture dari denah lantai 3.
