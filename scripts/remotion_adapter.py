"""Isolated adapter from the existing Python scene shape to Remotion local-media props.

This module is prototype-only. Production orchestration does not import or call it.
"""
from pathlib import Path
import shutil


SUPPORTED_VIDEO = {".mp4"}
SUPPORTED_AUDIO = {".wav", ".mp3", ".m4a"}


def _existing_asset(value, allowed, field):
    path = Path(value).expanduser().resolve(strict=True)
    if not path.is_file() or path.suffix.lower() not in allowed or path.stat().st_size <= 0:
        raise ValueError(f"{field} must be a non-empty supported local media file")
    return path


def stage_remotion_contract(scenes, music, output_dir):
    """Stage production-shaped {klip,audio,narasi} scenes into safe local test assets."""
    if not isinstance(scenes, list) or not 1 <= len(scenes) <= 6:
        raise ValueError("scenes must contain 1 to 6 items")

    music_path = _existing_asset(music, SUPPORTED_AUDIO, "music")
    validated = []
    for index, scene in enumerate(scenes):
        if not isinstance(scene, dict):
            raise ValueError(f"scene {index} must be an object")
        narration = scene.get("narasi")
        if not isinstance(narration, str) or not narration.strip():
            raise ValueError(f"scene {index} narasi must be non-empty text")
        footage = _existing_asset(scene.get("klip", ""), SUPPORTED_VIDEO, f"scene {index} klip")
        audio = _existing_asset(scene.get("audio", ""), SUPPORTED_AUDIO, f"scene {index} audio")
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
