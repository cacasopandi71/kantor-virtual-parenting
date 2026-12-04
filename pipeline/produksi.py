"""Menyambungkan Sutradara, Pengisi Suara, dan Editor.
Menghasilkan video di folder kerja dengan path absolut.
"""

import json
from pathlib import Path

from .credits import bangun_kredit
from .editor import rakit
from .suara import jalankan_rantai
from .job_checkpoint import file_identity


def produksi_video(
    skrip,
    workdir,
    musik_id,
    lisensi,
    cari,
    unduh,
    rantai_tts,
    folder_musik="musik",
    font="DejaVu Sans",
    on_stage=None,
    before_effect=None,
    checkpoint=None,
):
    workdir = Path(workdir).resolve()
    workdir.mkdir(parents=True, exist_ok=True)
    folder_musik = Path(folder_musik).resolve()
    klip = []
    dipakai = []
    adegan = []
    penyedia_tts = None
    emit = on_stage or (lambda stage, state: None)
    before = before_effect or (lambda: None)
    emit("sutradara", "working")
    emit("pengisi_suara", "working")

    try:
        for i, a in enumerate(skrip["adegan"]):
            saved = checkpoint.scene(i) if checkpoint is not None else {}
            k = saved.get("clip_metadata")
            if not isinstance(k, dict) or not k.get("id") or not k.get("file_url"):
                before()
                k = cari(a["kata_kunci_visual"], dipakai)
                if not isinstance(k, dict) or not k.get("id") or not k.get("file_url"):
                    raise RuntimeError(f"Hasil pencarian footage adegan {i} tidak valid")
                if checkpoint is not None:
                    checkpoint.update_scene(i, clip_metadata=k)
            dipakai.append(k["id"])

            tujuan_klip = workdir / f"klip{i}.mp4"
            berkas = checkpoint.valid_file(saved.get("clip_file")) if checkpoint is not None else None
            if berkas is None:
                before()
                berkas = Path(unduh(k["file_url"], tujuan_klip)).resolve()
                if not berkas.is_file() or berkas.stat().st_size == 0:
                    raise FileNotFoundError(f"Footage adegan {i} gagal diunduh: {berkas}")
                if checkpoint is not None:
                    checkpoint.update_scene(i, clip_file=file_identity(berkas))

            audio = workdir / f"suara{i}.mp3"
            audio_cached = checkpoint.valid_file(saved.get("audio_file")) if checkpoint is not None else None
            if audio_cached is None:
                before()
                penyedia_tts = jalankan_rantai(rantai_tts, a["narasi"], audio)
                if not audio.is_file() or audio.stat().st_size == 0:
                    raise FileNotFoundError(f"Audio adegan {i} gagal dibuat: {audio}")
                if checkpoint is not None:
                    checkpoint.update_scene(i, audio_file=file_identity(audio),
                                            tts_provider=penyedia_tts)
            else:
                audio = audio_cached
                penyedia_tts = saved.get("tts_provider", penyedia_tts)

            klip.append({
                x: k[x]
                for x in (
                    "provider", "id", "url", "pembuat", "lisensi", "license_url",
                    "resolusi_sumber", "orientasi_sumber"
                )
                if x in k
            })
            adegan.append({
                "klip": str(berkas),
                "audio": str(audio.resolve()),
                "narasi": a["narasi"]
            })
    except Exception:
        emit("sutradara", "error")
        emit("pengisi_suara", "error")
        raise
    else:
        emit("sutradara", "idle")
        emit("pengisi_suara", "idle")

    emit("lisensi", "working")
    try:
        kredit = bangun_kredit(klip, musik_id, lisensi)
        if musik_id not in lisensi:
            raise RuntimeError(f"Lisensi musik tidak ditemukan: {musik_id}")
        musik = (folder_musik / lisensi[musik_id]["berkas"]).resolve()
        if not musik.is_file() or musik.stat().st_size == 0:
            raise FileNotFoundError(f"Berkas musik tidak ditemukan atau kosong: {musik}")
    except Exception:
        emit("lisensi", "error")
        raise
    else:
        emit("lisensi", "idle")

    video = (workdir / f"{skrip['id']}.mp4").resolve()
    emit("editor", "working")
    try:
        before()
        info = rakit(adegan, video, workdir, musik=musik, font=font)
        if not video.is_file():
            raise FileNotFoundError(f"FFmpeg selesai tetapi video tidak ditemukan: {video}")
        ukuran = video.stat().st_size
        if ukuran < 1024:
            raise RuntimeError(f"Video hasil render terlalu kecil: {ukuran} byte ({video})")
    except Exception:
        emit("editor", "error")
        raise
    else:
        emit("editor", "idle")
    return {
        "video_path": str(video),
        "video_sha256": info["sha256"],
        "durasi": info["durasi"],
        "production": {
            "tts_provider": penyedia_tts,
            "music_id": musik_id,
            "credits": kredit,
            "clips": klip,
            "sumber_fakta": [
                {"lembaga": s["lembaga"], "url": s["url"]}
                for s in skrip.get("sumber", [])
            ]
        }
    }


if __name__ == "__main__":
    import sys
    from .sutradara import cari_klip, unduh
    from .suara import edge_tts_sintesis, google_cloud_tts_sintesis

    skrip = json.load(open(sys.argv[1], encoding="utf-8"))
    lisensi = json.load(open("musik/licenses.json", encoding="utf-8"))
    hasil = produksi_video(
        skrip,
        sys.argv[3] if len(sys.argv) > 3 else f".kerja/{skrip['id']}",
        sys.argv[2],
        lisensi,
        cari_klip,
        unduh,
        [
            ("edge_tts", edge_tts_sintesis),
            ("google_cloud_tts", google_cloud_tts_sintesis),
        ]
    )
    print(json.dumps(hasil, ensure_ascii=False, indent=2))
