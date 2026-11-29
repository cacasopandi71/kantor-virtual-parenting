"""Publisher YouTube. Aturan (dari STATUS_SCHEMA.md):
- Keputusan diambil dari Drive (sumber yang hanya bisa ditulis pemilik), BUKAN dari klaim `approval` di manifes.
- Checksum berkas yang akan diunggah dihitung ulang dari berkas yang diunduh.
- Unggah selalu `private`; penayangan lewat publishAt atau oleh pemilik.
- Tidak boleh unggah ganda: niat unggah disimpan DULU (callback `simpan` harus tahan lama, mis. commit ke
  branch data), dan setelah gagal di tengah jalan video dicari lewat penanda `ref` di deskripsi."""
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from .production import sha256_berkas
from .review import _pintu

DISCLAIMER = "Informasi ini bersifat umum dan bukan pengganti konsultasi dengan dokter atau psikolog."


class PersetujuanTidakSah(Exception):
    pass


def _wib():
    return datetime.now(timezone(timedelta(hours=7))).isoformat(timespec="seconds")


def _aman(t):
    return re.sub(r"[<>]", "", t or "").strip()


def bangun_judul(m):
    j = _aman(m["title"])
    return j if len(j) <= 100 else j[:99].rstrip() + "…"


def bangun_deskripsi(m, ref):
    p = m.get("production") or {}
    bagian = [_aman(m["title"])]
    if p.get("sumber_fakta"):
        bagian.append("Rujukan:\n" + "\n".join(f"- {s['lembaga']}: {s['url']}" for s in p["sumber_fakta"]))
    bagian += [DISCLAIMER, _aman(p["credits"]), f"(ref: {ref})"]
    return "\n\n".join(bagian)


def verifikasi_persetujuan(m, drive, cfg, workdir, izin_longgar=False):
    """Memastikan di Drive bahwa berkas memang disetujui dan tidak berubah. Mengembalikan path berkas unduhan."""
    if m.get("status") != "approved" or m.get("stage") != "publisher":
        raise PersetujuanTidakSah("manifes bukan status approved di tahap publisher")
    v, a = m.get("video") or {}, m.get("approval") or {}
    if not (v.get("file_id") and v.get("sha256")) or a.get("decision") != "approved" \
            or a.get("file_id") != v["file_id"] or a.get("sha256") != v["sha256"]:
        raise PersetujuanTidakSah("catatan persetujuan di manifes tidak konsisten")
    info = drive.info(v["file_id"])
    if info.get("trashed") or cfg["disetujui"] not in (info.get("parents") or []):
        raise PersetujuanTidakSah("berkas tidak berada di folder Disetujui")
    _pintu(drive, cfg["disetujui"], izin_longgar)  # PintuTerbuka bila robot bisa menulis
    path = Path(workdir) / f"{m['id']}.unggah.mp4"
    drive.unduh(v["file_id"], path)
    if sha256_berkas(path) != v["sha256"]:
        path.unlink(missing_ok=True)
        raise PersetujuanTidakSah("sha256 berkas berbeda dari yang disetujui; tinjau ulang")
    return path


def publikasikan(m, drive, yt, cfg, workdir, simpan, now=None, publish_at=None, izin_longgar=False,
                 kategori="26", untuk_anak=False):
    """Mengembalikan (manifes_baru, aksi). `simpan(manifes)` harus menyimpan secara tahan lama atau melempar galat."""
    now = now or _wib()
    if m.get("youtube_id"):
        return m, "sudah"
    path = verifikasi_persetujuan(m, drive, cfg, workdir, izin_longgar)
    try:
        ref = f"kv-{m['id']}"
        yid = None
        if (m.get("publikasi") or {}).get("status") == "mengunggah":  # percobaan sebelumnya terputus
            yid = yt.cari_ref(ref)
        if yid is None:
            m = dict(m, publikasi={"status": "mengunggah", "ref": ref, "mulai": now})
            simpan(m)  # gagal simpan = tidak ada unggahan
            yid = yt.unggah(path, bangun_judul(m), bangun_deskripsi(m, ref), publish_at=publish_at,
                            kategori=kategori, untuk_anak=untuk_anak)
            aksi = "diunggah"
        else:
            aksi = "diadopsi"
        catatan = ("Diunggah private, terjadwal tayang " + publish_at) if publish_at else \
                  "Diunggah private, menunggu Anda menayangkan di YouTube Studio"
        baru = dict(m, youtube_id=yid, status="scheduled", note=catatan, updated_at=now,
                    publikasi={"status": "selesai", "ref": ref})
        simpan(baru)
        return baru, aksi
    finally:
        path.unlink(missing_ok=True)


def sinkron_tayang(m, yt, now=None):
    """Perbarui status dari YouTube: public menjadi published; hilang atau gagal menjadi error."""
    if m.get("status") != "scheduled" or not m.get("youtube_id"):
        return m, "lewati"
    now, s = now or _wib(), yt.status(m["youtube_id"])
    if s is None:
        return dict(m, status="error", note="Video tidak ditemukan di YouTube", updated_at=now), "hilang"
    if s["unggah"] in ("failed", "rejected", "deleted"):
        return dict(m, status="error", note=f"YouTube melaporkan unggahan {s['unggah']}", updated_at=now), "gagal"
    if s["privasi"] == "public":
        return dict(m, status="published", note="Tayang", updated_at=now), "tayang"
    return m, "belum"


def main(argv=None):
    import argparse, json, os, shlex, subprocess, sys, tempfile
    from .drive import DriveNyata
    from .review import PintuTerbuka, muat_manifes, simpan_manifes
    from .youtube import YouTubeNyata
    ap = argparse.ArgumentParser(description="Publisher YouTube")
    ap.add_argument("perintah", choices=["unggah", "sinkron"])
    ap.add_argument("--manifests", required=True)
    ap.add_argument("--config", default="config/drive.json")
    ap.add_argument("--publish-at", help="waktu tayang ISO-8601 (UTC disarankan); kosong = tetap private")
    ap.add_argument("--izin-longgar", action="store_true")
    ap.add_argument("--setelah-simpan", help="perintah (tanpa shell) setelah tiap simpan, mis. skrip commit dan push; gagal = berhenti")
    x = ap.parse_args(argv)
    cfg = json.loads(Path(x.config).read_text(encoding="utf-8"))
    yt = YouTubeNyata(os.environ["YT_CLIENT_ID"], os.environ["YT_CLIENT_SECRET"], os.environ["YT_REFRESH_TOKEN"])
    drive = DriveNyata(json.loads(os.environ["GOOGLE_SERVICE_ACCOUNT_JSON"])) if x.perintah == "unggah" else None
    kode = 0
    with tempfile.TemporaryDirectory() as d:
        for p, m in muat_manifes(x.manifests):
            def simpan(baru, p=p):
                simpan_manifes(p, baru)
                if x.setelah_simpan:
                    subprocess.run(shlex.split(x.setelah_simpan), check=True)
            try:
                if x.perintah == "unggah":
                    if m.get("status") != "approved":
                        continue
                    _, aksi = publikasikan(m, drive, yt, cfg, d, simpan, publish_at=x.publish_at, izin_longgar=x.izin_longgar)
                else:
                    baru, aksi = sinkron_tayang(m, yt)
                    if baru is not m:
                        simpan(baru)
                print(f"{m['id']}: {aksi}")
            except (PersetujuanTidakSah, PintuTerbuka) as e:
                print(f"{m['id']}: DITOLAK: {e}", file=sys.stderr); kode = 1
            except Exception as e:  # unggah terputus: manifes tetap 'mengunggah', run berikutnya mencari ref
                print(f"{m['id']}: GALAT {type(e).__name__}", file=sys.stderr); kode = 1
    return kode


if __name__ == "__main__":
    raise SystemExit(main())
