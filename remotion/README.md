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

## Batasan keselamatan

- Workflow GitHub Actions hanya berjalan manual.
- Tidak mengakses secret produksi.
- Tidak mengunggah ke Google Drive atau YouTube.
- Tidak mengubah workflow produksi lama.
- Aset audio dibuat secara lokal dan senyap; tidak menggunakan API eksternal.

Sebelum integrasi, hasil harus lolos pemeriksaan resolusi 1080x1920, 30 FPS, stream audio/video, durasi, dan ukuran file.
