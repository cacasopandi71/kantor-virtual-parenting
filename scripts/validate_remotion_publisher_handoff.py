#!/usr/bin/env python3
"""Validate and package a Remotion render for the existing CEO review pipeline.

This tool is intentionally offline: it does not contact Drive, GitHub, or YouTube.
It refuses to invent production provenance or QA scores.
"""
import argparse
import hashlib
import json
import math
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

HEX64 = re.compile(r"^[a-f0-9]{64}$")
QA_KEYS = ("kehangatan", "akurasi", "kesesuaian_usia")


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def script_digest(script):
    raw = json.dumps(script, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def probe_video(path):
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "stream=codec_type,codec_name,width,height,avg_frame_rate,sample_rate,channels",
         "-show_entries", "format=duration", "-of", "json", str(path)],
        check=True, capture_output=True, text=True,
    )
    data = json.loads(result.stdout)
    streams = data.get("streams") or []
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if video is None or audio is None:
        raise ValueError("Video wajib memiliki stream video dan audio")
    try:
        duration = float(data["format"]["duration"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("Durasi video tidak dapat dibaca") from exc
    if not math.isfinite(duration):
        raise ValueError("Durasi video tidak valid")
    if (video.get("codec_name"), video.get("width"), video.get("height"), video.get("avg_frame_rate")) != ("h264", 1080, 1920, "30/1"):
        raise ValueError("Video harus H.264 1080x1920 30fps")
    if (audio.get("codec_name"), audio.get("sample_rate"), audio.get("channels")) != ("aac", "48000", 2):
        raise ValueError("Audio harus AAC stereo 48kHz")
    if not 0 < duration <= 180:
        raise ValueError("Durasi video harus 0-180 detik")
    return {"lolos": True, "codec": "h264", "width": 1080, "height": 1920,
            "fps": 30, "audio_codec": "aac", "sample_rate": 48000,
            "channels": 2, "duration_seconds": round(duration, 3),
            "size_bytes": Path(path).stat().st_size}


def validate(evidence, script, metadata, video):
    errors = []
    required = ("id", "title", "llm_provider", "tts_provider", "music_id", "credits")
    for key in required:
        if not isinstance(evidence.get(key), str) or not evidence[key].strip():
            errors.append(f"evidence.{key} wajib diisi dengan nilai sebenarnya")
    digest = script_digest(script)
    if evidence.get("script_sha256") != digest:
        errors.append("evidence.script_sha256 tidak cocok dengan file script")
    if not HEX64.fullmatch(digest):
        errors.append("checksum skrip tidak valid")
    clips = evidence.get("clips")
    if not isinstance(clips, list) or not clips:
        errors.append("evidence.clips wajib berisi jejak aset/ilustrasi yang dapat ditelusuri")
    else:
        for i, clip in enumerate(clips):
            if not isinstance(clip, dict) or not all(
                isinstance(clip.get(k), str) and clip[k].strip()
                for k in ("provider", "id", "url")
            ):
                errors.append(f"evidence.clips[{i}] wajib memiliki provider, id, url")
            elif urlsplit(clip["url"]).scheme != "https" or not urlsplit(clip["url"]).netloc:
                errors.append(f"evidence.clips[{i}].url harus berupa URL HTTPS yang dapat ditelusuri")
    qa = evidence.get("qa")
    if not isinstance(qa, dict):
        errors.append("evidence.qa wajib berisi penilaian manual")
    else:
        for key in QA_KEYS:
            value = qa.get(key)
            if type(value) not in (int, float) or not 1 <= value <= 5:
                errors.append(f"evidence.qa.{key} wajib berupa skor 1-5 yang benar-benar dinilai")
            elif value < 4:
                errors.append(f"evidence.qa.{key} di bawah ambang 4")
        if not isinstance(qa.get("reviewed_by"), str) or not qa["reviewed_by"].strip():
            errors.append("evidence.qa.reviewed_by wajib mencatat penilai manusia")
        if not isinstance(qa.get("reviewed_at"), str) or not qa["reviewed_at"].strip():
            errors.append("evidence.qa.reviewed_at wajib mencatat waktu penilaian")
        else:
            try:
                datetime.fromisoformat(qa["reviewed_at"].replace("Z", "+00:00"))
            except ValueError:
                errors.append("evidence.qa.reviewed_at harus berupa tanggal/waktu ISO-8601")
    if metadata.get("fps") != 30 or metadata.get("timingQuality") not in ("word-boundary", "estimated"):
        errors.append("metadata Remotion tidak memiliki fps/timingQuality yang dikenali")
    if not isinstance(metadata.get("voice"), str) or not metadata["voice"].strip():
        errors.append("metadata.voice wajib menyebut suara narator yang benar-benar digunakan")
    audio_duration = metadata.get("audioDurationSeconds")
    if (
        isinstance(audio_duration, bool)
        or not isinstance(audio_duration, (int, float))
        or not math.isfinite(audio_duration)
        or audio_duration <= 0
    ):
        errors.append("metadata.audioDurationSeconds harus berupa durasi positif yang valid")
    if metadata.get("timingQuality") == "estimated" and (
        not isinstance(metadata.get("timingSource"), str)
        or not metadata["timingSource"].strip()
    ):
        errors.append("metadata.timingSource wajib menjelaskan sumber estimasi timing")
    if not Path(video).is_file() or Path(video).stat().st_size <= 100_000:
        errors.append("video tidak ditemukan atau terlalu kecil")
    return errors, digest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--video", required=True)
    parser.add_argument("--metadata", required=True)
    parser.add_argument("--script", required=True)
    parser.add_argument("--evidence", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    evidence = load_json(args.evidence)
    script = load_json(args.script)
    metadata = load_json(args.metadata)
    errors, digest = validate(evidence, script, metadata, args.video)
    if errors:
        raise SystemExit("HANDOFF DITOLAK:\n- " + "\n- ".join(errors))

    qc = probe_video(args.video)
    production = {
        "script_sha256": digest,
        "llm_provider": evidence["llm_provider"],
        "tts_provider": evidence["tts_provider"],
        "music_id": evidence["music_id"],
        "credits": evidence["credits"],
        "clips": evidence["clips"],
        "qa": {k: evidence["qa"][k] for k in QA_KEYS},
        "renderer": "Remotion",
        "render_qc": qc,
        "narration": {
            "voice": metadata["voice"],
            "timing_quality": metadata["timingQuality"],
            "timing_source": metadata.get("timingSource", ""),
            "audio_duration_seconds": metadata["audioDurationSeconds"],
        },
        "human_review": {
            "reviewed_by": evidence["qa"]["reviewed_by"],
            "reviewed_at": evidence["qa"]["reviewed_at"],
        },
    }
    manifest = {
        "id": evidence["id"],
        "title": evidence["title"],
        "stage": "arsip",
        "status": "ok",
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "script": script,
        "production": production,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"result": "valid", "manifest": str(out), "id": evidence["id"],
                      "timing_quality": metadata["timingQuality"], "video_qc": qc}, ensure_ascii=False))


if __name__ == "__main__":
    main()
