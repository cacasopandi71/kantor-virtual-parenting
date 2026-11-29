"""Smoke test Drive bridge. Uploads then deletes a tiny temporary text file."""
import argparse, hashlib, json, tempfile, uuid
from pathlib import Path
from pipeline.drive import buat_drive_dari_env


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config/drive.json")
    args = ap.parse_args()
    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    for k in ("menunggu", "disetujui", "ditolak", "pemilik"):
        if not cfg.get(k): raise SystemExit(f"config/drive.json: {k} belum diisi")
    drive = buat_drive_dari_env()
    health = drive.health()
    print("1. Bridge health: OK —", health.get("bridge"))
    folder = drive.folder_info(cfg["menunggu"])
    print("2. Folder Menunggu-Review: OK —", folder.get("name"))
    # Buktikan folder keputusan dapat dibaca; bridge tetap tidak menyediakan operasi tulis ke sana.
    approved = drive.folder_info(cfg["disetujui"])
    rejected = drive.folder_info(cfg["ditolak"])
    print("3. Folder keputusan dapat dibaca: OK —", approved.get("name"), "/", rejected.get("name"))
    name = "__drive-test-" + uuid.uuid4().hex + ".txt"
    content = ("Kantor Virtual Parenting Drive bridge smoke test\n" + uuid.uuid4().hex + "\n").encode()
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / name
        path.write_bytes(content)
        uploaded = drive.unggah(path, cfg["menunggu"], name, "File uji otomatis; akan dihapus")
    try:
        info = drive.info(uploaded["id"])
        if cfg["menunggu"] not in (info.get("parents") or []): raise RuntimeError("File uji tidak berada di Menunggu-Review")
        if uploaded.get("md5") and uploaded["md5"] != hashlib.md5(content, usedforsecurity=False).hexdigest():
            raise RuntimeError("MD5 file uji tidak cocok")
        print("4. Upload resumable + verifikasi metadata: OK")
    finally:
        drive.hapus_file_uji(uploaded["id"])
    print("5. Penghapusan file uji: OK")
    print("HASIL: Drive bridge smoke test lulus.")

if __name__ == "__main__": main()
