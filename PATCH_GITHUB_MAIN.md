# Terapkan patch Apps Script Bridge ke GitHub branch main

Paket ini adalah snapshot lengkap v8.1 dengan perubahan bridge, bukan perubahan yang sudah didorong ke repositori GitHub Anda.

Jika repositori Anda sudah berisi v8.1, salin/perbarui file-file berikut ke branch `main` dengan mempertahankan struktur folder:

- `pipeline/drive.py`
- `pipeline/orchestrator.py`
- `pipeline/review.py`
- `pipeline/publisher.py`
- `requirements.txt`
- `.github/workflows/produksi-v8.yml`
- `.github/workflows/uji-drive.yml` (baru)
- `apps-script/drive-bridge/Code.gs` dan `appsscript.json` (baru)
- `tools/test_drive_bridge.py` (baru)
- `docs/SETUP_APPS_SCRIPT_DRIVE.md` (baru)
- `tests/test_drive_bridge.py` (baru)
- dokumentasi README/PIPELINE/setup yang diperbarui

Jangan hapus konfigurasi aktif Anda (`config/drive.json`, `config/sumber.json`, `musik/licenses.json`). Pertahankan ID folder yang sudah Anda isi. Jangan commit secret, token, atau file kredensial.

Urutan aman: (1) commit file bridge dan client; (2) buat/deploy Apps Script sesuai panduan; (3) set `DRIVE_BRIDGE_URL` dan `DRIVE_BRIDGE_SECRET` di GitHub; (4) jalankan hanya workflow `Uji Koneksi Google Drive`; (5) jangan aktifkan produksi sampai smoke test lulus.
