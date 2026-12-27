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
- `sceneDurationFrames`: durasi per adegan, dibatasi 90–180 frame (3–6 detik) pada 30 FPS.
- Total durasi dihitung otomatis dari jumlah adegan × durasi per adegan.
- Kartu adegan memiliki animasi masuk dan keluar berdasarkan durasi aktual.
- Ukuran teks judul, subjudul, label, dan caption menyesuaikan panjang salinan; pemenggalan kata panjang diizinkan agar tidak melewati lebar kartu.

## Batasan keselamatan

- Workflow GitHub Actions berjalan pada push ke branch prototipe, pull request ke `main`, atau pemicu manual.
- Tidak mengakses secret produksi.
- Tidak mengunggah ke Google Drive atau YouTube.
- Tidak mengubah workflow produksi lama.
- Aset audio uji dibuat secara lokal sebagai WAV senyap 36 detik, mencakup batas maksimum komposisi (6 adegan × 6 detik); tidak menggunakan API eksternal.
- CI merender dua kasus batas: minimum 1 adegan × 90 frame (3 detik) dan maksimum 6 adegan × 180 frame (36 detik), lalu memeriksa jumlah frame, resolusi, durasi, dan stream audio.
- CI merender materi sintetis dengan judul, subjudul, label, dan caption panjang untuk menguji penyesuaian tipografi.
- CI menghasilkan dua contact sheet terpisah: contoh dasar dan naskah panjang. Contact sheet naskah panjang memuat cuplikan dari ketiga adegan untuk pemeriksaan visual.

Workflow CI memeriksa resolusi 1080x1920, 30 FPS, tepat 360 frame untuk contoh tiga adegan × 120 frame, stream audio/video, durasi, dan ukuran file. CI juga merender dan memeriksa batas minimum 90 frame serta maksimum 1080 frame.

Prototipe ini tetap hanya untuk data sintetis dan tidak menjadi jalur produksi.
