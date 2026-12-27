"""Isolated adapter from the existing Python scene shape to Remotion local-media props.

This module is prototype-only. Production orchestration does not import or call it.
"""
from pathlib import Path
import json
import shutil
import subprocess


SUPPORTED_VIDEO = {".mp4"}
SUPPORTED_AUDIO = {".wav", ".mp3", ".m4a"}


def _existing_asset(value, allowed, field, expected_stream):
    try:
        path = Path(value).expanduser().resolve(strict=True)
    except (OSError, TypeError, ValueError) as exc:
        raise ValueError(f"{field} must be an existing local media file") from exc
    if not path.is_file() or path.suffix.lower() not in allowed or path.stat().st_size <= 0:
        raise ValueError(f"{field} must be a non-empty supported local media file")

    # Extension and byte-size checks alone allow corrupt or mislabeled media through.
    # Probe every source before staging so failures happen before Remotion starts.
    try:
        result = subprocess.run(
            [
                "ffprobe", "-v", "error", "-show_entries",
                "stream=codec_type", "-show_entries", "format=duration",
                "-of", "json", str(path),
            ],
            check=True, capture_output=True, text=True, timeout=20,
        )
        probe = json.loads(result.stdout)
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError) as exc:
        raise ValueError(f"{field} is not readable media (ffprobe validation failed)") from exc

    streams = probe.get("streams", [])
    duration = probe.get("format", {}).get("duration")
    try:
        valid_duration = float(duration) > 0
    except (TypeError, ValueError):
        valid_duration = False
    if not valid_duration or not any(s.get("codec_type") == expected_stream for s in streams):
        raise ValueError(f"{field} must contain a valid {expected_stream} stream with positive duration")
    return path


def stage_remotion_contract(scenes, music, output_dir):
    """Stage production-shaped {klip,audio,narasi} scenes into safe local test assets."""
    if not isinstance(scenes, list) or not 1 <= len(scenes) <= 6:
        raise ValueError("scenes must contain 1 to 6 items")

    music_path = _existing_asset(music, SUPPORTED_AUDIO, "music", "audio")
    validated = []
    for index, scene in enumerate(scenes):
        if not isinstance(scene, dict):
            raise ValueError(f"scene {index} must be an object")
        narration = scene.get("narasi")
        if not isinstance(narration, str) or not narration.strip():
            raise ValueError(f"scene {index} narasi must be non-empty text")
        footage = _existing_asset(scene.get("klip", ""), SUPPORTED_VIDEO, f"scene {index} klip", "video")
        audio = _existing_asset(scene.get("audio", ""), SUPPORTED_AUDIO, f"scene {index} audio", "audio")
        validated.append((footage, audio, narration.strip()))

    destination = Path(output_dir).resolve()
    destination.mkdir(parents=True, exist_ok=True)

    music_name = "adapter-music" + music_path.suffix.lower()
    shutil.copy2(music_path, destination / music_name)
    mapped = []
    for index, (footage, audio, narration) in enumerate(validated):
        footage_name = f"adapter-scene-{index}.mp4"
        narration_name = f"adapter-narration-{index}" + audio.suffix.lower()
        shutil.copy2(footage, destination / footage_name)
        shutil.copy2(audio, destination / narration_name)
        mapped.append({
            "footage": footage_name,
            "narration": narration_name,
            "narrationText": narration,
            "label": f"Adegan {index + 1}",
            "caption": narration[:300],
        })

    return {
        "title": "Uji adapter Albiruni Studio",
        "music": music_name,
        "musicVolume": 0.12,
        "scenes": mapped,
    }
