"""Render two fully synthetic scenes locally, then verify the resulting MP4.

No external footage, TTS, music, Pixabay, Drive, YouTube, or production orchestrator.
All generated files live in a TemporaryDirectory and are deleted automatically.
"""
import shutil
import subprocess
import tempfile
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline.editor import rakit
from pipeline.qc import periksa_video


def run_ffmpeg(*args):
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *args],
        check=True,
        capture_output=True,
        text=True,
    )


def main():
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise SystemExit("ffmpeg dan ffprobe wajib tersedia untuk smoke test media.")
    filters = subprocess.run(
        ["ffmpeg", "-hide_banner", "-filters"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    if "subtitles" not in filters:
        raise SystemExit("FFmpeg build harus menyediakan filter subtitles/libass.")

    with tempfile.TemporaryDirectory(prefix="kvp-media-smoke-") as folder:
        root = Path(folder)
        scenes = []
        for index, (color, frequency, text) in enumerate((
            ("red", 440, "Uji adegan sintetis pertama."),
            ("blue", 660, "Uji adegan sintetis kedua."),
        )):
            clip = root / f"synthetic-{index}.mp4"
            audio = root / f"synthetic-{index}.mp3"
            run_ffmpeg(
                "-f", "lavfi",
                "-i", f"color=c={color}:s=540x960:r=30:d=1.2",
                "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                str(clip),
            )
            run_ffmpeg(
                "-f", "lavfi",
                "-i", f"sine=frequency={frequency}:sample_rate=44100:duration=1.2",
                "-c:a", "libmp3lame", "-b:a", "96k",
                str(audio),
            )
            scenes.append({
                "klip": str(clip),
                "audio": str(audio),
                "narasi": text,
            })

        output = root / "synthetic-smoke.mp4"
        rendered = rakit(scenes, output, root, musik=None)
        qc = periksa_video(output, durasi_maks=30)

        if not output.is_file() or output.stat().st_size < 1024:
            raise SystemExit("Video sintetis tidak terbentuk atau ukurannya tidak valid.")
        if (rendered["lebar"], rendered["tinggi"]) != (1080, 1920):
            raise SystemExit("Dimensi hasil render tidak sesuai.")
        if qc["fps"] != 30.0:
            raise SystemExit("Frame rate hasil render tidak sesuai 30 fps.")
        if not qc["lolos"]:
            raise SystemExit("Video sintetis gagal QC.")

        print("Synthetic scene generation: PASS (2 local scenes)")
        print("FFmpeg assembly: PASS")
        print("Subtitle rendering: PASS")
        print("Audio/video streams: PASS")
        print(f"Video QC: PASS ({qc['lebar']}x{qc['tinggi']} at {qc['fps']} fps)")
        print(f"Duration: {qc['durasi']} seconds")
        print("External media/TTS providers: NOT ACCESSED")
        print("Google Drive / YouTube / Publisher: NOT ACCESSED")
        print("Non-production synthetic media assembly smoke test: PASS")


if __name__ == "__main__":
    main()
