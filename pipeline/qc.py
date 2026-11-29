"""Quality control teknis untuk berkas MP4 final menggunakan ffprobe."""
import json
import shutil
import subprocess
from pathlib import Path


class VideoTidakLolos(Exception):
    pass


def periksa_video(path, durasi_maks=180):
    path = Path(path)
    if not path.is_file() or path.stat().st_size < 1024:
        raise VideoTidakLolos("file video tidak ada atau terlalu kecil")
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise VideoTidakLolos("ffprobe tidak tersedia")
    p = subprocess.run([ffprobe, "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height",
                        "-of", "json", str(path)], capture_output=True, text=True)
    if p.returncode:
        raise VideoTidakLolos("ffprobe gagal membaca video")
    try:
        data = json.loads(p.stdout)
        streams = data["streams"]
        v = next(x for x in streams if x.get("codec_type") == "video")
        a = next(x for x in streams if x.get("codec_type") == "audio")
        dur = float(data["format"]["duration"])
    except (ValueError, KeyError, StopIteration, TypeError):
        raise VideoTidakLolos("video harus memiliki stream video, audio, dan durasi valid") from None
    masalah = []
    if (v.get("width"), v.get("height")) != (1080, 1920):
        masalah.append("resolusi harus 1080x1920")
    if not 0 < dur <= durasi_maks:
        masalah.append(f"durasi harus 0 sampai {durasi_maks} detik")
    if not v.get("width") or not a.get("codec_type"):
        masalah.append("stream video/audio tidak lengkap")
    if masalah:
        raise VideoTidakLolos("; ".join(masalah))
    return {"lolos": True, "lebar": 1080, "tinggi": 1920, "durasi": round(dur, 2),
            "ukuran_byte": path.stat().st_size}
