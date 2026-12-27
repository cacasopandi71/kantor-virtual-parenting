"""Generate natural Indonesian Edge-TTS narration samples for isolated Remotion tests."""
from pathlib import Path
import subprocess
import sys

# Executing a script from scripts/ places that folder, not the repository root, on sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline.suara import edge_tts_sintesis, SUARA_BAWAAN

SCENES = [
    "Setiap anak berkembang dengan kecepatannya sendiri. Pada usia dua sampai lima tahun, belajar berpakaian bisa dimulai dari langkah sederhana.",
    "Ajak anak memilih pakaian yang nyaman. Beri dua pilihan agar ia merasa dilibatkan dan belajar mengambil keputusan.",
    "Mulailah dari bagian yang mudah, seperti memasukkan tangan ke lengan baju. Tunjukkan perlahan, lalu beri kesempatan anak mencoba.",
    "Saat anak kesulitan, dampingi dengan sabar. Berikan bantuan secukupnya, tanpa terburu-buru mengambil alih.",
]

def main():
    out = Path("out/edge-tts-samples")
    out.mkdir(parents=True, exist_ok=True)
    for index, text in enumerate(SCENES, start=1):
        mp3 = out / f"narration-{index}-id-ID-ArdiNeural.mp3"
        edge_tts_sintesis(text, mp3, suara=SUARA_BAWAAN, rate="+0%", max_attempts=5)
        print(f"PASS {mp3.name}: {mp3.stat().st_size} bytes")
        # Convert every real narration sample so the four-scene adapter render uses speech, not tones.
        if index <= len(SCENES):
            wav = Path("public/remotion-test") / f"narration-{index-1}.wav"
            subprocess.run(
                ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(mp3),
                 "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(wav)],
                check=True,
            )
            probe = subprocess.run(
                ["ffprobe", "-v", "error", "-show_entries", "format=duration",
                 "-of", "default=noprint_wrappers=1:nokey=1", str(wav)],
                check=True, capture_output=True, text=True,
            )
            duration = float(probe.stdout.strip())
            if duration <= 0:
                raise RuntimeError(f"Invalid narration duration: {wav}")
            print(f"PASS Remotion source {wav.name}: {duration:.2f}s")
    (out / "voice-info.txt").write_text(
        "Provider: Microsoft Edge-TTS\nVoice: id-ID-ArdiNeural\nLanguage: Indonesian (id-ID)\nRate: +0%\n",
        encoding="utf-8",
    )

if __name__ == "__main__":
    main()
