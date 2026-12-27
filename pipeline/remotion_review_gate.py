"""Strict pre-upload gate for Remotion manifests; never contacts external services."""
from datetime import datetime
import math
from pathlib import Path

from scripts.validate_remotion_publisher_handoff import probe_video, script_digest


class RemotionReviewGateError(ValueError):
    """Remotion package is incomplete or no longer matches its rendered media."""


def validate_remotion_review_gate(manifest, video_path):
    if not isinstance(manifest, dict):
        raise RemotionReviewGateError("Manifest harus berupa objek")
    production = manifest.get("production")
    if not isinstance(production, dict):
        raise RemotionReviewGateError("production harus berupa objek")
    if production.get("renderer") != "Remotion":
        return None

    script = manifest.get("script")
    if not isinstance(script, dict):
        raise RemotionReviewGateError("Remotion wajib menyertakan objek script kanonik")
    if production.get("script_sha256") != script_digest(script):
        raise RemotionReviewGateError("Checksum script Remotion tidak cocok")

    qa = production.get("qa")
    if not isinstance(qa, dict):
        raise RemotionReviewGateError("production.qa harus berupa objek penilaian")
    for key in ("kehangatan", "akurasi", "kesesuaian_usia"):
        value = qa.get(key)
        if type(value) not in (int, float) or not 4 <= value <= 5:
            raise RemotionReviewGateError(f"production.qa.{key} wajib bernilai 4 atau 5")

    review = production.get("human_review")
    if not isinstance(review, dict):
        raise RemotionReviewGateError("production.human_review harus berupa objek")
    if not isinstance(review.get("reviewed_by"), str) or not review["reviewed_by"].strip():
        raise RemotionReviewGateError("Remotion wajib mencatat human_review.reviewed_by")
    reviewed_at = review.get("reviewed_at")
    if not isinstance(reviewed_at, str) or not reviewed_at.strip():
        raise RemotionReviewGateError("Remotion wajib mencatat human_review.reviewed_at")
    try:
        datetime.fromisoformat(reviewed_at.replace("Z", "+00:00"))
    except ValueError as exc:
        raise RemotionReviewGateError("human_review.reviewed_at harus berupa tanggal/waktu ISO-8601") from exc

    narration = production.get("narration")
    if not isinstance(narration, dict):
        raise RemotionReviewGateError("production.narration harus berupa objek")
    if not isinstance(narration.get("voice"), str) or not narration["voice"].strip():
        raise RemotionReviewGateError("Remotion wajib mencatat narration.voice")
    if narration.get("timing_quality") not in ("word-boundary", "estimated"):
        raise RemotionReviewGateError("Remotion narration.timing_quality tidak valid")
    if narration["timing_quality"] == "estimated" and not (
        isinstance(narration.get("timing_source"), str) and narration["timing_source"].strip()
    ):
        raise RemotionReviewGateError("Remotion timing_source wajib menjelaskan estimasi")
    duration = narration.get("audio_duration_seconds")
    if (
        isinstance(duration, bool)
        or not isinstance(duration, (int, float))
        or not math.isfinite(duration)
        or duration <= 0
    ):
        raise RemotionReviewGateError("Remotion audio_duration_seconds tidak valid")

    recorded = production.get("render_qc")
    if not isinstance(recorded, dict) or recorded.get("lolos") is not True:
        raise RemotionReviewGateError("Remotion render_qc belum berstatus lolos")

    path = Path(video_path)
    if not path.is_file() or path.stat().st_size <= 100_000:
        raise RemotionReviewGateError("File video Remotion tidak ditemukan atau terlalu kecil")

    try:
        actual = probe_video(path)
    except Exception as exc:
        raise RemotionReviewGateError(f"FFprobe menolak media Remotion: {exc}") from exc

    for key in ("codec", "width", "height", "fps", "audio_codec", "sample_rate", "channels", "size_bytes"):
        if recorded.get(key) != actual.get(key):
            raise RemotionReviewGateError(f"render_qc.{key} tidak cocok dengan file video aktual")
    recorded_duration = recorded.get("duration_seconds")
    if (
        isinstance(recorded_duration, bool)
        or not isinstance(recorded_duration, (int, float))
        or not math.isfinite(recorded_duration)
        or abs(recorded_duration - actual["duration_seconds"]) > 0.01
    ):
        raise RemotionReviewGateError("render_qc.duration_seconds tidak cocok dengan file video aktual")
    return actual
