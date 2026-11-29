"""Menyambungkan Sutradara, Pengisi Suara, dan Editor. Menghasilkan video di folder kerja dan
blok `production` (tanpa qa dan script_sha256, yang berasal dari Penjaga)."""
import json
from pathlib import Path
from .credits import bangun_kredit
from .editor import rakit
from .suara import jalankan_rantai


def produksi_video(skrip, workdir, musik_id, lisensi, cari, unduh, rantai_tts, folder_musik="musik", font="DejaVu Sans"):
    workdir = Path(workdir); workdir.mkdir(parents=True, exist_ok=True)
    klip, dipakai, adegan, penyedia_tts = [], [], [], None
    for i, a in enumerate(skrip["adegan"]):
        k = cari(a["kata_kunci_visual"], dipakai)
        dipakai.append(k["id"])
        berkas = unduh(k["file_url"], workdir / f"klip{i}.mp4")
        audio = workdir / f"suara{i}.mp3"
        penyedia_tts = jalankan_rantai(rantai_tts, a["narasi"], audio)
        klip.append({x: k[x] for x in ("provider", "id", "url", "pembuat", "lisensi", "license_url", "resolusi_sumber", "orientasi_sumber") if x in k})
        adegan.append({"klip": berkas, "audio": audio, "narasi": a["narasi"]})
    kredit = bangun_kredit(klip, musik_id, lisensi)  # gagal sebelum render bila jejak tidak lengkap
    musik = Path(folder_musik) / lisensi[musik_id]["berkas"]
    if not musik.is_file() or musik.stat().st_size == 0:
        raise FileNotFoundError(f"berkas musik tidak ditemukan atau kosong: {musik}")
    video = workdir / f"{skrip['id']}.mp4"
    info = rakit(adegan, video, workdir, musik=musik, font=font)
    return {"video_path": str(video), "video_sha256": info["sha256"], "durasi": info["durasi"],
            "production": {"tts_provider": penyedia_tts, "music_id": musik_id, "credits": kredit, "clips": klip,
                           "sumber_fakta": [{"lembaga": s["lembaga"], "url": s["url"]} for s in skrip.get("sumber", [])]}}


if __name__ == "__main__":  # python -m pipeline.produksi skrip.json musik_id [folder_kerja]
    import sys
    from .sutradara import cari_klip, unduh
    from .suara import edge_tts_sintesis
    skrip = json.load(open(sys.argv[1], encoding="utf-8"))
    lisensi = json.load(open("musik/licenses.json", encoding="utf-8"))
    hasil = produksi_video(skrip, sys.argv[3] if len(sys.argv) > 3 else f".kerja/{skrip['id']}", sys.argv[2], lisensi,
                           cari_klip, unduh, [("edge_tts", edge_tts_sintesis)])
    print(json.dumps(hasil, ensure_ascii=False, indent=2))
