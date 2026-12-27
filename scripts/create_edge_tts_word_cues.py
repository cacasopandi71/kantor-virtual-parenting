"""Generate Edge-TTS audio and subtitle cues from real WordBoundary metadata.

This is an isolated Remotion research utility. It writes only to caller-supplied
local paths and does not touch Drive, manifests, YouTube, or production workflows.
"""
import argparse
import asyncio
import json
import subprocess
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
        start_frame = max(0, group[0][1] * fps // TICKS_PER_SECOND)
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


def estimated_cues_from_audio(text, audio_path, fps=DEFAULT_FPS, words_per_cue=4):
    """Estimate cue timing from measured MP3 duration; never label as WordBoundary."""
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(audio_path)],
        check=True, capture_output=True, text=True,
    )
    duration_seconds = float(probe.stdout.strip())
    if duration_seconds <= 0:
        raise RuntimeError("Could not measure synthesized audio duration")
    words = text.split()
    if not words:
        raise ValueError("text must contain words")
    groups = [words[i:i + words_per_cue] for i in range(0, len(words), words_per_cue)]
    weights = [sum(len(word) for word in group) + len(group) - 1 for group in groups]
    total_weight = sum(weights)
    total_frames = max(1, round(duration_seconds * fps))
    cues, cursor, consumed = [], 0, 0
    for index, (group, weight) in enumerate(zip(groups, weights)):
        consumed += weight
        end = total_frames if index == len(groups) - 1 else round(total_frames * consumed / total_weight)
        cues.append({
            "text": " ".join(group),
            "startFrame": cursor,
            "durationFrames": max(1, end - cursor),
        })
        cursor = end
    return cues, len(words), duration_seconds


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--text", required=True)
    parser.add_argument("--audio", required=True, help="Output MP3 path")
    parser.add_argument("--cues", required=True, help="Output JSON cue path")
    parser.add_argument("--voice", default="id-ID-ArdiNeural")
    parser.add_argument("--rate", default="+0%")
    parser.add_argument("--fps", type=int, default=DEFAULT_FPS)
    parser.add_argument("--words-per-cue", type=int, default=4)
    parser.add_argument("--allow-estimated-cues", action="store_true",
                        help="Fallback to cue timing estimated from measured audio duration")
    args = parser.parse_args()

    audio, boundaries = asyncio.run(synthesize(args.text, args.voice, args.rate))
    audio_path, cues_path = Path(args.audio), Path(args.cues)
    audio_path.parent.mkdir(parents=True, exist_ok=True)
    cues_path.parent.mkdir(parents=True, exist_ok=True)
    audio_path.write_bytes(audio)

    if boundaries:
        cues = boundaries_to_cues(boundaries, args.fps, args.words_per_cue)
        source = "Edge-TTS WordBoundary metadata"
        timing_quality = "word-boundary"
        word_count = len(boundaries)
        duration_seconds = None
    elif args.allow_estimated_cues:
        cues, word_count, duration_seconds = estimated_cues_from_audio(
            args.text, audio_path, args.fps, args.words_per_cue
        )
        source = "estimated from measured synthesized MP3 duration; not WordBoundary metadata"
        timing_quality = "estimated"
    else:
        raise RuntimeError("Edge-TTS returned no WordBoundary metadata; refusing estimated subtitles")

    cues_path.write_text(json.dumps({
        "voice": args.voice,
        "fps": args.fps,
        "source": source,
        "timingQuality": timing_quality,
        "audioDurationSeconds": duration_seconds,
        "wordCount": word_count,
        "cues": cues,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Generated {audio_path} and {len(cues)} {timing_quality} cues for {word_count} words")


if __name__ == "__main__":
    main()
