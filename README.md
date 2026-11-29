# Kantor Virtual Parenting ID

Proyek pribadi dan non-komersial. Saat ini berisi dasbor 3D dan alat pembuat `status.json`.
**Pipeline pembuat video belum ada**, sehingga dasbor tampil dalam mode DEMO.

## Isi

| Lokasi | Kegunaan |
|---|---|
| `public/index.html` | Dasbor. Hanya folder `public/` yang diterbitkan sebagai situs. |
| `tools/status_tool.py` | Membuat dan memeriksa `status.json` |
| `contoh/` | Data contoh dan contoh workflow (belum aktif) |
| `tests/` | Uji Python (jalan otomatis di Actions) dan uji dasbor (manual, butuh Playwright) |
| `STATUS_SCHEMA.md` | Kontrak `status.json` versi 2 |
| `status.example.json` | Contoh. Bukan data asli. |
| `vercel.json` | Pengaturan deploy statis |

## Perintah lokal

```bash
python -m unittest discover -s tests
python tools/status_tool.py validate status.example.json
python -m http.server -d public    # buka http://localhost:8000
```

## Keamanan

- Jangan commit API key, token, atau file kredensial. Simpan di GitHub Actions Secrets.
- `.gitignore` tidak melindungi file yang diunggah lewat peramban. Periksa daftar file sebelum commit.
- Sebelum menampilkan data asli, pastikan siapa saja yang bisa membuka situsnya.
