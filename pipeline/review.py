"""Alur review: kirim video ke Menunggu-Review, lalu baca keputusan pemilik dari folder.

Model keamanan:
- Pemilik menyetujui dengan MEMINDAHKAN berkas ke folder Disetujui (atau Ditolak) di Drive.
- Robot hanya boleh MEMBACA folder Disetujui dan Ditolak. Sebelum menerima keputusan, robot
  memeriksa bahwa dirinya tidak bisa menulis ke folder itu; jika bisa, keputusan ditolak
  (gagal tertutup), karena siapa pun yang memegang kredensial robot bisa memalsukannya.
- Keputusan terikat pada checksum: berkas diunduh ulang dan dibandingkan dengan sha256 saat
  dikirim, jadi video yang berubah setelah dikirim tidak pernah menjadi 'approved'.
- Waktu keputusan = waktu terdeteksi oleh robot, bukan waktu pemilik memindahkan berkas."""
import hashlib, json, os, tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from .production import periksa_produksi, sha256_berkas


class PintuTerbuka(Exception):
    """Robot bisa menulis ke folder keputusan, jadi keputusan tidak bisa dipercaya."""


class SiapKirimGagal(Exception):
    pass


def _wib():
    return datetime.now(timezone(timedelta(hours=7))).isoformat(timespec="seconds")


def md5_berkas(path):
    h = hashlib.md5(usedforsecurity=False)
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def antar_ke_review(m, video_path, drive, folder_menunggu, now=None):
    """Mengembalikan manifes baru (stage ceo, status waiting). Gagal bila jejak produksi belum lengkap."""
    masalah = periksa_produksi(dict(m, stage="arsip"))
    if masalah:
        raise SiapKirimGagal("; ".join(masalah))
    sha, md5 = sha256_berkas(video_path), md5_berkas(video_path)
    r = drive.unggah(video_path, folder_menunggu, f"{m['id']}.mp4", m.get("title", ""))
    if r.get("md5") and r["md5"] != md5:
        raise SiapKirimGagal("checksum Drive tidak cocok dengan berkas lokal; unggahan rusak")
    return dict(m, stage="ceo", status="waiting", note="Menunggu persetujuan CEO", updated_at=now or _wib(),
                url=f"https://drive.google.com/file/d/{r['id']}/view",
                video={"file_id": r["id"], "sha256": sha, "md5": md5})


def _pintu(drive, folder_id, izin_longgar):
    """True bila pintu longgar dan diizinkan; False bila ketat; melempar PintuTerbuka bila longgar dan tidak diizinkan."""
    if drive.folder_bisa_ditulis(folder_id):
        if not izin_longgar:
            raise PintuTerbuka(f"robot bisa menulis ke folder {folder_id}; jadikan robot hanya Pelihat di folder itu")
        return True
    return False


def _galat(m, catatan, now):
    return dict(m, status="error", note=catatan, updated_at=now)


def rekonsiliasi(m, drive, cfg, workdir, now=None, izin_longgar=False):
    """Membaca posisi berkas di Drive. Mengembalikan (manifes_baru, aksi)."""
    if m.get("status") != "waiting" or m.get("stage") != "ceo":
        return m, "lewati"
    now, v = now or _wib(), m["video"]
    info = drive.info(v["file_id"])
    induk = set(info.get("parents") or [])
    if info.get("trashed"):
        return _galat(m, "Berkas di tempat sampah Drive", now), "error"
    if cfg["disetujui"] in induk:
        longgar = _pintu(drive, cfg["disetujui"], izin_longgar)
        tmp = Path(workdir) / f"{m['id']}.cek"
        drive.unduh(v["file_id"], tmp)
        try:
            sha = sha256_berkas(tmp)
        finally:
            tmp.unlink(missing_ok=True)
        md5_drive = info.get("md5Checksum")
        if sha != v["sha256"] or (md5_drive and v.get("md5") and md5_drive != v["md5"]):
            return _galat(m, "Berkas berubah setelah dikirim; kirim ulang untuk review", now), "berubah"
        appr = {"decision": "approved", "file_id": v["file_id"], "sha256": v["sha256"],
                "decided_at": now, "decided_by": cfg["pemilik"]}
        if longgar:
            appr["tingkat"] = "longgar"
        return dict(m, stage="publisher", status="approved", note="Disetujui, menunggu unggah",
                    updated_at=now, approval=appr), "disetujui"
    if cfg["ditolak"] in induk:
        longgar = _pintu(drive, cfg["ditolak"], izin_longgar)
        alasan = (info.get("description") or "").strip() or "Dipindahkan ke folder Ditolak tanpa alasan tertulis"
        appr = {"decision": "rejected", "file_id": v["file_id"], "sha256": v["sha256"], "decided_at": now,
                "decided_by": cfg["pemilik"], "reason": alasan}
        if longgar:
            appr["tingkat"] = "longgar"
        return dict(m, stage="ceo", status="rejected", note="Ditolak", updated_at=now, approval=appr), "ditolak"
    if cfg["menunggu"] in induk:
        return m, "menunggu"
    return _galat(m, "Berkas ada di folder yang tidak dikenal", now), "error"


def muat_manifes(folder):
    return [(p, json.loads(p.read_text(encoding="utf-8"))) for p in sorted(Path(folder).glob("*.json"))]


def simpan_manifes(path, m):
    path = Path(path)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(m, f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def main(argv=None):
    import argparse, sys
    from .drive import DriveNyata
    ap = argparse.ArgumentParser(description="Alur review Drive")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("antar"); a.add_argument("manifes"); a.add_argument("video")
    r = sub.add_parser("rekonsiliasi"); r.add_argument("--manifests", required=True)
    r.add_argument("--izin-longgar", action="store_true", help="terima keputusan walau robot bisa menulis (LEMAH)")
    for p in (a, r):
        p.add_argument("--config", default="config/drive.json")
    x = ap.parse_args(argv)
    cfg = json.loads(Path(x.config).read_text(encoding="utf-8"))
    drive = DriveNyata(json.loads(os.environ["GOOGLE_SERVICE_ACCOUNT_JSON"]))
    try:
        if x.cmd == "antar":
            p = Path(x.manifes)
            simpan_manifes(p, antar_ke_review(json.loads(p.read_text(encoding="utf-8")), x.video, drive, cfg["menunggu"]))
            print("OK: dikirim ke Menunggu-Review")
        else:
            with tempfile.TemporaryDirectory() as d:
                for p, m in muat_manifes(x.manifests):
                    baru, aksi = rekonsiliasi(m, drive, cfg, d, izin_longgar=x.izin_longgar)
                    if baru is not m:
                        simpan_manifes(p, baru)
                    print(f"{m['id']}: {aksi}")
    except (PintuTerbuka, SiapKirimGagal) as e:
        print(f"GAGAL: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
