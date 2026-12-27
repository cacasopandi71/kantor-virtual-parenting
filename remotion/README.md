# Prototipe Remotion — Albiruni Studio

Prototipe terisolasi untuk menguji render video vertikal. Belum terhubung ke pipeline produksi Python, Drive Bridge, manifest, atau YouTube Publisher.

## Lokal

```bash
npm install
node scripts/create_remotion_test_audio.mjs
npx remotion studio remotion/index.ts
```

Render uji:

```bash
mkdir -p out
npx remotion render remotion/index.ts ParentingShort out/remotion-prototype.mp4 --props=remotion/sample-props.json --license-key=free-license
```

## Parameter komposisi

- `title` dan `subtitle`: judul serta pengantar video.
- `scenes`: 1–6 adegan, masing-masing berisi `label` dan `caption`.
- `scenes[].layout`: opsional, pilih `card`, `quote`, atau `checklist`; jika tidak diisi, layout bergilir otomatis.
- `sceneDurationFrames`: durasi per adegan, dibatasi 90–180 frame (3–6 detik) pada 30 FPS.
- Total durasi dihitung otomatis dari jumlah adegan × durasi per adegan.
- Setiap layout memiliki hierarki visual, warna, bentuk kartu, dan animasi masuk yang konsisten.
- Indikator adegan dan progress bar bergerak mengikuti frame aktif hingga akhir video.
- Perpindahan antaradegan menggunakan crossfade 12 frame agar pergantian kartu tidak menyisakan jeda kosong.
- Ukuran teks judul, subjudul, label, dan caption menyesuaikan panjang salinan; pemenggalan kata panjang diizinkan agar tidak melewati lebar kartu.

## Batasan keselamatan

- Workflow GitHub Actions berjalan pada push ke branch prototipe, pull request ke `main`, atau pemicu manual.
- Tidak mengakses secret produksi.
- Tidak mengunggah ke Google Drive atau YouTube.
- Tidak mengubah workflow produksi lama.
- Aset audio uji dibuat secara lokal sebagai WAV senyap 36 detik, mencakup batas maksimum komposisi (6 adegan × 6 detik); tidak menggunakan API eksternal.
- CI merender kasus minimum 1 adegan × 90 frame, maksimum 6 adegan × 180 frame, dan materi sintetis dengan judul, subjudul, label, serta caption panjang.
- CI menghasilkan contact sheet dasar dan naskah panjang untuk pemeriksaan visual.

Prototipe ini tetap hanya untuk data sintetis dan tidak menjadi jalur produksi.
