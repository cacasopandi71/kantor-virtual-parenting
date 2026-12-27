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

## Template input contract

The composition accepts one JSON props file. The contract is documented in `props.schema.json` and checked by `scripts/validate_remotion_props.mjs` before CI rendering.

- `title`: 1–160 characters.
- `subtitle`: 1–260 characters.
- `sceneDurationFrames`: integer 90–180 (3–6 seconds at 30 FPS).
- `scenes`: 1–6 items; each requires `label` (max 120) and `caption` (max 300).
- `layout`: optional `card`, `quote`, or `checklist`.
- Unknown fields and invalid layouts are rejected before rendering.

Validate a props file locally:

```bash
node scripts/validate_remotion_props.mjs remotion/sample-props.json
node --test scripts/validate_remotion_props.test.mjs
npm run remotion:test:renderer
```

The schema and validator make the template input explicit. Unit tests cover the props contract, while renderer CLI tests verify missing arguments, invalid file extensions, malformed JSON, and invalid props are rejected before Remotion starts. These checks do not connect the prototype to production content sources or workflows.

## Render dari naskah JSON

Contoh naskah siap pakai empat adegan tersedia di `remotion/examples/parenting-short.sample.json`. CI memvalidasi dan merender contoh ini melalui CLI proyek, lalu memeriksa MP4 1080×1920, 30 FPS, 480 frame (16 detik), serta stream audio. Contact sheet empat adegan ikut disimpan sebagai artefak untuk pemeriksaan visual. Untuk render lokal setelah dependensi terpasang dan audio uji dibuat:

```bash
npm run remotion:render -- remotion/examples/parenting-short.sample.json out/parenting-short-sample.mp4
```

Perintah akan memeriksa format JSON, batas panjang teks, jumlah adegan, durasi, dan layout sebelum menjalankan Remotion. Hasilnya disimpan sebagai MP4 di lokasi yang diberikan. Renderer menggunakan Free License flag untuk pengujian lokal; pastikan penggunaan Anda memenuhi ketentuan lisensi Remotion yang berlaku.

## Batasan keselamatan

- Workflow GitHub Actions berjalan pada push ke branch prototipe, pull request ke `main`, atau pemicu manual.
- Tidak mengakses secret produksi.
- Tidak mengunggah ke Google Drive atau YouTube.
- Tidak mengubah workflow produksi lama.
- Aset audio uji dibuat secara lokal sebagai WAV senyap 36 detik, mencakup batas maksimum komposisi (6 adegan × 6 detik); tidak menggunakan API eksternal.
- CI merender kasus minimum 1 adegan × 90 frame, maksimum 6 adegan × 180 frame, dan materi sintetis dengan judul, subjudul, label, serta caption panjang.
- CI menghasilkan contact sheet dasar, naskah panjang, dan contoh parenting empat adegan untuk pemeriksaan visual.

Prototipe ini tetap hanya untuk data sintetis dan tidak menjadi jalur produksi.
