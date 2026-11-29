"""Editor: merakit video vertikal 1080x1920 dengan FFmpeg (subtitle ASS dibakar, musik latar, loudnorm)."""
import json, re, subprocess
from pathlib import Path
from .production import sha256_berkas

W, H, FPS, JEDA = 1080, 1920, 30, 0.35


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=width,height,codec_type",
                          "-of", "json", str(path)], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def durasi(path):
    return float(probe(path)["format"]["duration"])


def pecah_narasi(teks, maks_kata=4):
    k = teks.split()
    return [" ".join(k[i:i + maks_kata]) for i in range(0, len(k), maks_kata)]


def _waktu(d):
    cs = round(d * 100)
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def _bersih(t):
    return re.sub(r"[{}\\]", "", t).replace("\n", " ")


def buat_ass(adegan, font="DejaVu Sans"):
    """adegan: [{'narasi','seg'}] dengan seg = durasi segmen video. Baris dibagi proporsional panjang teks."""
    kepala = (f"[Script Info]\nScriptType: v4.00+\nPlayResX: {W}\nPlayResY: {H}\nWrapStyle: 0\n\n"
              "[V4+ Styles]\nFormat: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,"
              "Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,"
              "MarginR,MarginV,Encoding\n"
              f"Style: Default,{font},74,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,6,0,2,80,80,430,1\n\n"
              "[Events]\nFormat: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n")
    baris, t0 = [], 0.0
    for a in adegan:
        potongan = pecah_narasi(_bersih(a["narasi"]))
        bicara = max(a["seg"] - JEDA, 0.1)
        total = sum(len(p) for p in potongan) or 1
        t = t0
        for p in potongan:
            d = bicara * len(p) / total
            baris.append(f"Dialogue: 0,{_waktu(t)},{_waktu(t + d)},Default,,0,0,0,,{p}")
            t += d
        t0 += a["seg"]
    return kepala + "\n".join(baris) + "\n"


def rakit(adegan, keluar, workdir, musik=None, vol_musik=0.12, font="DejaVu Sans"):
    """adegan: [{'klip','audio','narasi'}]. Mengembalikan info video jadi (durasi, ukuran, sha256)."""
    workdir, keluar = Path(workdir), Path(keluar)
    for a in adegan:
        a["seg"] = durasi(a["audio"]) + JEDA
    total = sum(a["seg"] for a in adegan)
    (workdir / "sub.ass").write_text(buat_ass(adegan, font), encoding="utf-8")
    n, cmd, filt = len(adegan), ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"], []
    for a in adegan:
        cmd += ["-stream_loop", "-1", "-t", f"{a['seg']:.3f}", "-i", str(a["klip"])]
    for a in adegan:
        cmd += ["-i", str(a["audio"])]
    for i, a in enumerate(adegan):
        filt.append(f"[{i}:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,fps={FPS},"
                    f"trim=duration={a['seg']:.3f},setpts=PTS-STARTPTS,format=yuv420p[v{i}]")
        filt.append(f"[{n + i}:a]aformat=sample_rates=44100:channel_layouts=stereo,apad=whole_dur={a['seg']:.3f},"
                    f"atrim=0:{a['seg']:.3f},asetpts=PTS-STARTPTS[a{i}]")
    filt.append("".join(f"[v{i}][a{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=1[vc][ac]")
    filt.append("[vc]subtitles=sub.ass[vout]")
    if musik:
        cmd += ["-stream_loop", "-1", "-i", str(musik)]
        filt.append(f"[{2 * n}:a]aformat=sample_rates=44100:channel_layouts=stereo,volume={vol_musik},atrim=0:{total:.3f}[mu]")
        filt.append("[ac][mu]amix=inputs=2:duration=first:dropout_transition=0,loudnorm=I=-16:TP=-1.5:LRA=11[aout]")
    else:
        filt.append("[ac]loudnorm=I=-16:TP=-1.5:LRA=11[aout]")
    cmd += ["-filter_complex", ";".join(filt), "-map", "[vout]", "-map", "[aout]", "-c:v", "libx264", "-preset", "medium",
            "-crf", "20", "-pix_fmt", "yuv420p", "-r", str(FPS), "-c:a", "aac", "-b:a", "128k",
            "-movflags", "+faststart", str(keluar.resolve())]
    subprocess.run(cmd, cwd=workdir, check=True, capture_output=True, text=True)  # cwd: sub.ass tanpa path
    info = probe(keluar)
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    return {"durasi": float(info["format"]["duration"]), "lebar": v["width"], "tinggi": v["height"],
            "sha256": sha256_berkas(keluar)}
