
"""Editor video vertikal 1080x1920 dengan FFmpeg.

Fitur:
- Footage vertikal dengan crop otomatis.
- Narasi per adegan.
- Subtitle ASS dibakar ke video.
- Musik latar.
- Loudness normalization.
- Diagnostik FFmpeg yang menampilkan penyebab kegagalan.
"""

import json
import re
import subprocess
from pathlib import Path

from .production import sha256_berkas


W, H, FPS, JEDA = 1080, 1920, 30, 0.35


def jalankan_perintah(cmd, cwd=None):
    """Jalankan perintah dan tampilkan stderr jika gagal."""

    try:
        return subprocess.run(
            cmd,
            cwd=cwd,
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace"
        )

    except subprocess.CalledProcessError as exc:
        stderr = (exc.stderr or "").strip()
        stdout = (exc.stdout or "").strip()

        pesan = [
            f"Perintah gagal dengan exit code {exc.returncode}.",
            f"Program: {cmd[0]}"
        ]

        if stderr:
            pesan.append("Pesan FFmpeg/FFprobe:\n" + stderr[-12000:])

        if stdout:
            pesan.append("Output:\n" + stdout[-4000:])

        raise RuntimeError("\n".join(pesan)) from exc


def probe(path):
    """Membaca metadata media menggunakan ffprobe."""

    path = Path(path)

    if not path.is_file():
        raise FileNotFoundError(f"File media tidak ditemukan: {path}")

    cmd = [
        "ffprobe",
        "-v", "error",
        "-show_entries",
        "format=duration:stream=width,height,codec_type",
        "-of", "json",
        str(path)
    ]

    hasil = jalankan_perintah(cmd)
    return json.loads(hasil.stdout)


def durasi(path):
    """Mengembalikan durasi media dalam detik."""

    info = probe(path)
    nilai = info.get("format", {}).get("duration")

    if nilai is None:
        raise ValueError(f"Durasi media tidak ditemukan: {path}")

    hasil = float(nilai)

    if hasil <= 0:
        raise ValueError(f"Durasi media tidak valid: {path}")

    return hasil


def pecah_narasi(teks, maks_kata=4):
    """Memecah narasi menjadi kelompok kata untuk subtitle."""

    kata = str(teks).split()

    return [
        " ".join(kata[i:i + maks_kata])
        for i in range(0, len(kata), maks_kata)
    ]


def _waktu(d):
    """Konversi detik menjadi format waktu ASS."""

    cs = round(d * 100)

    return (
        f"{cs // 360000}:"
        f"{cs // 6000 % 60:02d}:"
        f"{cs // 100 % 60:02d}."
        f"{cs % 100:02d}"
    )


def _bersih(t):
    """Membersihkan karakter khusus subtitle ASS."""

    t = str(t)
    t = re.sub(r"[{}\\]", "", t)
    return t.replace("\n", " ").replace("\r", " ")


def buat_ass(adegan, font="DejaVu Sans"):
    """Membuat file subtitle ASS dari daftar adegan."""

    kepala = (
        f"[Script Info]\n"
        f"ScriptType: v4.00+\n"
        f"PlayResX: {W}\n"
        f"PlayResY: {H}\n"
        f"WrapStyle: 0\n\n"
        "[V4+ Styles]\n"
        "Format: Name,Fontname,Fontsize,PrimaryColour,"
        "SecondaryColour,OutlineColour,BackColour,Bold,"
        "Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,"
        "Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,"
        "MarginR,MarginV,Encoding\n"
        f"Style: Default,{font},74,&H00FFFFFF,&H00FFFFFF,"
        "&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,"
        "6,0,2,80,80,430,1\n\n"
        "[Events]\n"
        "Format: Layer,Start,End,Style,Name,MarginL,MarginR,"
        "MarginV,Effect,Text\n"
    )

    baris = []
    t0 = 0.0

    for adegan_item in adegan:
        potongan = pecah_narasi(
            _bersih(adegan_item["narasi"])
        )

        bicara = max(adegan_item["seg"] - JEDA, 0.1)
        total = sum(len(p) for p in potongan) or 1

        t = t0

        for potongan_teks in potongan:
            d = bicara * len(potongan_teks) / total

            baris.append(
                f"Dialogue: 0,{_waktu(t)},"
                f"{_waktu(t + d)},Default,,0,0,0,,"
                f"{potongan_teks}"
            )

            t += d

        t0 += adegan_item["seg"]

    return kepala + "\n".join(baris) + "\n"


def rakit(
    adegan,
    keluar,
    workdir,
    musik=None,
    vol_musik=0.12,
    font="DejaVu Sans"
):
    """Merakit video dan mengembalikan metadata hasilnya."""

    workdir = Path(workdir).resolve()
    keluar = Path(keluar)

    if not workdir.is_dir():
        raise FileNotFoundError(
            f"Folder kerja tidak ditemukan: {workdir}"
        )

    if not adegan:
        raise ValueError("Daftar adegan kosong.")

    if not 0 <= float(vol_musik) <= 1:
        raise ValueError("Volume musik harus antara 0 dan 1.")

    adegan = [dict(a) for a in adegan]

    # Validasi file dan hitung durasi setiap adegan.
    for nomor, item in enumerate(adegan):
        for kolom in ("klip", "audio", "narasi"):
            if kolom not in item:
                raise ValueError(
                    f"Adegan {nomor}: kolom {kolom} tidak tersedia."
                )

        item["klip"] = Path(item["klip"]).resolve()
        item["audio"] = Path(item["audio"]).resolve()

        if not item["klip"].is_file():
            raise FileNotFoundError(
                f"Footage adegan {nomor} tidak ditemukan: "
                f"{item['klip']}"
            )

        if not item["audio"].is_file():
            raise FileNotFoundError(
                f"Audio adegan {nomor} tidak ditemukan: "
                f"{item['audio']}"
            )

        item["seg"] = durasi(item["audio"]) + JEDA

    total = sum(item["seg"] for item in adegan)

    if total <= 0:
        raise ValueError("Total durasi video tidak valid.")

    # Subtitle dibuat di folder kerja.
    file_subtitle = workdir / "sub.ass"

    file_subtitle.write_text(
        buat_ass(adegan, font),
        encoding="utf-8"
    )

    n = len(adegan)

    cmd = [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel", "error"
    ]

    filt = []

    # Input footage.
    for item in adegan:
        cmd += [
            "-stream_loop", "-1",
            "-t", f"{item['seg']:.3f}",
            "-i", str(item["klip"])
        ]

    # Input narasi.
    for item in adegan:
        cmd += [
            "-i", str(item["audio"])
        ]

    # Filter video dan audio setiap adegan.
    for i, item in enumerate(adegan):
        seg = item["seg"]

        filt.append(
            f"[{i}:v]"
            f"scale={W}:{H}:force_original_aspect_ratio=increase,"
            f"crop={W}:{H},"
            f"setsar=1,"
            f"fps={FPS},"
            f"trim=duration={seg:.3f},"
            f"setpts=PTS-STARTPTS,"
            f"format=yuv420p[v{i}]"
        )

        filt.append(
            f"[{n + i}:a]"
            f"aformat=sample_rates=44100:channel_layouts=stereo,"
            f"apad=whole_dur={seg:.3f},"
            f"atrim=0:{seg:.3f},"
            f"asetpts=PTS-STARTPTS[a{i}]"
        )

    # Gabungkan seluruh adegan.
    masukan_concat = "".join(
        f"[v{i}][a{i}]"
        for i in range(n)
    )

    filt.append(
        f"{masukan_concat}"
        f"concat=n={n}:v=1:a=1[vc][ac]"
    )

    # Bakar subtitle menggunakan path absolut.
    subtitle_filter_path = (
        file_subtitle.as_posix()
        .replace(":", r"\:")
        .replace("'", r"\'")
    )

    filt.append(
        f"[vc]subtitles='{subtitle_filter_path}'[vout]"
    )

    # Musik latar.
    if musik:
        musik = Path(musik).resolve()

        if not musik.is_file():
            raise FileNotFoundError(
                f"File musik tidak ditemukan: {musik}"
            )

        cmd += [
            "-stream_loop", "-1",
            "-i", str(musik)
        ]

        filt.append(
            f"[{2 * n}:a]"
            f"aformat=sample_rates=44100:channel_layouts=stereo,"
            f"volume={float(vol_musik):.3f},"
            f"atrim=0:{total:.3f}[mu]"
        )

        filt.append(
            "[ac][mu]"
            "amix=inputs=2:duration=first:dropout_transition=0,"
            "loudnorm=I=-16:TP=-1.5:LRA=11[aout]"
        )

    else:
        filt.append(
            "[ac]loudnorm=I=-16:TP=-1.5:LRA=11[aout]"
        )

    # File hasil.
    keluar_path = (
        keluar if keluar.is_absolute()
        else workdir / keluar
    )

    keluar_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    cmd += [
        "-filter_complex", ";".join(filt),
        "-map", "[vout]",
        "-map", "[aout]",
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", "20",
        "-pix_fmt", "yuv420p",
        "-r", str(FPS),
        "-c:a", "aac",
        "-b:a", "128k",
        "-movflags", "+faststart",
        str(keluar_path.resolve())
    ]

    # Tampilkan diagnostik FFmpeg apabila gagal.
    print(
        f"Memulai perakitan {n} adegan. "
        f"Durasi target: {total:.2f} detik."
    )

    jalankan_perintah(
        cmd,
        cwd=workdir
    )

    # Validasi hasil.
    info = probe(keluar_path)

    video_stream = next(
        (
            stream for stream in info.get("streams", [])
            if stream.get("codec_type") == "video"
        ),
        None
    )

    if video_stream is None:
        raise RuntimeError(
            "FFmpeg selesai tetapi stream video tidak ditemukan."
        )

    return {
        "durasi": float(info["format"]["duration"]),
        "lebar": video_stream["width"],
        "tinggi": video_stream["height"],
        "sha256": sha256_berkas(keluar_path)
    }
