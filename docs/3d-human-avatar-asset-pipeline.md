# Human Avatar GLB/GLTF Asset Pipeline

This repository keeps a procedural avatar as the guaranteed fallback. Realistic human models are loaded only after an approved, licensed asset is added; the application must never silently fetch an unknown third-party model.

## Runtime contract

The shared engine exposes `loadAvatarModel({ url, loader, height, position, rotationY })`.

- `loader` is a Three.js-compatible `GLTFLoader` instance (same Three.js revision as the renderer).
- `url` must point to a same-origin, repository-hosted `.glb` or `.gltf` asset.
- `height` normalizes the model to the requested world-space height (default: 3 units).
- The returned `group` is ground-aligned and centered horizontally.
- Meshes cast and receive shadows; embedded PBR materials and textures are retained.
- If animation clips exist, the result includes an `AnimationMixer` and named `actions`.
- The caller owns mixer updates (call `mixer.update(deltaSeconds)`) and fallback behavior.

The loader is deliberately dependency-injected. Do not add a second Three.js copy or load an unpinned loader from a floating CDN URL.

## Asset acceptance checklist

Every model added under `public/assets/avatars/` must have:

1. A documented source URL and creator.
2. A license that explicitly permits commercial use, modification, and web redistribution; retain the license/attribution file alongside the asset.
3. A humanoid rig with a documented skeleton and named clips where animation is included.
4. Neutral/rest pose, feet at ground level, forward direction documented, and realistic human proportions.
5. PBR materials with packed/optimized textures; no external texture paths that can break after deployment.
6. A mobile LOD or a mesh/texture budget suitable for mid-range Android devices.

Do not add assets with unclear provenance, scraped model files, watermarked previews, or non-redistributable marketplace downloads.

## Performance targets

These are project acceptance targets, not claims about an existing asset:

| Target | Preferred budget |
| --- | --- |
| Mobile GLB per character | 1–3 MB |
| Desktop GLB per character | 3–8 MB |
| Texture dimensions | 1K mobile; 2K desktop maximum unless justified |
| Draw calls | Keep each character to a small material set |
| Animation | Reuse clips and update mixers only while visible |
| Scene fallback | Existing procedural avatar remains available |

Load only the model variant needed for the current device class. Avoid loading all 12 high-detail characters simultaneously on mobile; use shared assets, LOD, and visibility-aware loading.

## Rollout sequence

1. Add one approved sample model plus its license and attribution.
2. Validate skeleton orientation, scale, materials, shadow behavior, and animation clips in a preview deployment.
3. Wire a feature-flagged loader into the public and CEO renderers with procedural fallback on every load/parse failure.
4. Test Chromium WebGL screenshots at desktop and mobile viewports, then test on a physical Android device.
5. Expand to role-specific models only after memory, network, and frame-time budgets pass.

No third-party model is bundled by this change. Until a reviewed asset is added, the live application continues to render its current procedural avatars.

## Audit aset yang sudah berada di repositori (6 Desember 2026)

| Aset | Ukuran tersimpan | Status penerimaan |
| --- | ---: | --- |
| `business-woman.glb` | 17,535,348 byte (16.72 MiB) | Belum lolos: di atas anggaran mobile dan belum ada lisensi/atribusi pendamping yang terverifikasi |
| `man-in-t-shirt.glb` | 16,745,328 byte (15.97 MiB) | Belum lolos: di atas anggaran mobile dan belum ada lisensi/atribusi pendamping yang terverifikasi |

Kedua file tetap dipertahankan di repositori, tetapi **belum dimuat oleh halaman kantor**. Keberadaan file saja bukan bukti hak redistribusi, rig humanoid yang kompatibel, atau klip animasi berjalan/mengetik. Metadata animasi, orientasi tulang, material, dan perilaku saat runtime masih harus diperiksa dengan GLTFLoader yang dipatok ke Three.js r128.

### Gate sebelum integrasi

- [ ] Sumber, pembuat, dan lisensi komersial/redistribusi dikonfirmasi.
- [ ] Metadata GLB berhasil dibaca oleh GLTFLoader r128; jumlah mesh, material, tekstur, node, dan ukuran tekstur dicatat.
- [ ] Skeleton humanoid dan nama klip animasi diverifikasi; jika tidak ada klip, model tidak boleh dipakai untuk gerak berjalan.
- [ ] Pose netral, arah depan, tinggi, dan bounding box diverifikasi; telapak kaki harus tepat di permukaan lantai.
- [ ] Varian mobile dioptimalkan ke 1–3 MB per karakter atau dibuktikan memenuhi anggaran memori/jaringan perangkat sasaran.
- [ ] Lazy loading, batas jumlah model aktif, dan fallback prosedural diuji pada desktop serta Android.

Jangan mengaktifkan model-model ini di halaman publik/CEO sebelum semua gate di atas lulus. Pertahankan avatar prosedural dan animasi mengetik yang sekarang sebagai jalur produksi.
