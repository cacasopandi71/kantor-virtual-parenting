"""Generate Edge-TTS audio and subtitle cues from real WordBoundary metadata.

This is an isolated Remotion research utility. It writes only to caller-supplied
local paths and does not touch Drive, manifests, YouTube, or production workflows.
"""
import argparse
import asyncio
import json
from pathlib import Path

TICKS_PER_SECOND = 10_000_000
DEFAULT_FPS = 30


def boundaries_to_cues(boundaries, fps=DEFAULT_FPS, words_per_cue=4):
    if not isinstance(fps, int) or fps <= 0:
        raise ValueError("fps must be a positive integer")
    if not isinstance(words_per_cue, int) or words_per_cue < 1:
        raise ValueError("words_per_cue must be a positive integer")
    if not boundaries:
        raise ValueError("at least one word boundary is required")

    normalized = []
    previous_start = -1
    for item in boundaries:
        text = str(item.get("text", "")).strip()
        offset = item.get("offset")
        duration = item.get("duration")
        if not text or not isinstance(offset, int) or not isinstance(duration, int):
            raise ValueError("each boundary needs text and integer offset/duration")
        if offset < 0 or duration <= 0 or offset < previous_start:
            raise ValueError("word boundaries must be positive and chronological")
        previous_start = offset
        normalized.append((text, offset, duration))

    cues = []
    for start in range(0, len(normalized), words_per_cue):
        group = normalized[start:start + words_per_cue]
        start_frame = max(0, int(group[0][1] * fps // TICKS_PER_SECOND))
        end_ticks = group[-1][1] + group[-1][2]
        end_frame = max(start_frame + 1, (end_ticks * fps + TICKS_PER_SECOND - 1) // TICKS_PER_SECOND)
        cues.append({
            "text": " ".join(word for word, _, _ in group),
            "startFrame": start_frame,
            "durationFrames": end_frame - start_frame,
        })
    return cues


async def synthesize(text, voice, rate):
    import edge_tts

    audio = bytearray()
    boundaries = []
    communicate = edge_tts.Communicate(text, voice, rate=rate)
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            audio.extend(chunk["data"])
        elif chunk["type"] == "WordBoundary":
            data = chunk["data"]
            boundaries.append({
                "text": data.get("text", ""),
                "offset": data.get("offset"),
                "duration": data.get("duration"),
            })
    if len(audio) < 128:
        raise RuntimeError("Edge-TTS returned no usable audio")
    if not boundaries:
        raise RuntimeError("Edge-TTS returned no WordBoundary metadata; refusing estimated subtitles")
    return bytes(audio), boundaries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--text", required=True)
    parser.add_argument("--audio", required=True, help="Output MP3 path")
    parser.add_argument("--cues", required=True, help="Output JSON cue path")
    parser.add_argument("--voice", default="id-ID-ArdiNeural")
    parser.add_argument("--rate", default="+0%")
    parser.add_argument("--fps", type=int, default=DEFAULT_FPS)
    parser.add_argument("--words-per-cue", type=int, default=4)
    args = parser.parse_args()

    audio, boundaries = asyncio.run(synthesize(args.text, args.voice, args.rate))
    cues = boundaries_to_cues(boundaries, args.fps, args.words_per_cue)
    audio_path, cues_path = Path(args.audio), Path(args.cues)
    audio_path.parent.mkdir(parents=True, exist_ok=True)
    cues_path.parent.mkdir(parents=True, exist_ok=True)
    audio_path.write_bytes(audio)
    cues_path.write_text(json.dumps({
        "voice": args.voice,
        "fps": args.fps,
        "source": "Edge-TTS WordBoundary metadata",
        "wordCount": len(boundaries),
        "cues": cues,
    }, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8")
    print(f"Generated {audio_path} and {len(cues)} timestamped cues from {len(boundaries)} words")


if __name__ == "__main__":
    main()
