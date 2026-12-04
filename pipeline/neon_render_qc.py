"""Drive-free render/QC service used by the Neon queue worker.

This extracts only the expensive production stages from the legacy orchestrator.
It deliberately does not read Drive configuration, create Drive clients, publish,
write GitHub manifests, or make CEO decisions.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from .job_checkpoint import JobCheckpoint
from .llm_router import Router
from .manajer import judul_terbaru
from .peneliti import teliti
from .penjaga import jaga_skrip
from .produksi import produksi_video
from .providers import bangun_rantai
from .qc import periksa_video
from .suara import edge_tts_sintesis, google_cloud_tts_sintesis
from .sutradara import cari_klip, unduh

ROOT = Path(__file__).resolve().parent.parent
WIB = timezone(timedelta(hours=7))


class NeonRenderQCError(RuntimeError):
    """Render/QC could not produce a safe, job-bound artifact."""


class _LeaseBoundRouter:
    """Apply lease checks around every LLM provider request made by Router."""

    def __init__(self, router: Any, guard: Any):
        self._router = router
        self._guard = guard

    def tanya(self, *args: Any, **kwargs: Any) -> Any:
        self._guard.assert_active()
        result = self._router.tanya(*args, **kwargs)
        self._guard.assert_active()
        return result


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise NeonRenderQCError(f"Konfigurasi tidak dapat dibaca: {path.name}") from exc


def render_qc_job(
    job: dict[str, Any],
    guard: Any,
    *,
    sumber_path: str | Path | None = None,
    musik_path: str | Path | None = None,
    work_root: str | Path | None = None,
    font: str = "DejaVu Sans",
) -> dict[str, Any]:
    """Run research, script QA, render and technical QC for one claimed queue job.

    Research/script generation remains at-least-once if a process crashes
    before the immutable script fingerprint is checkpointed. Once that boundary
    is reached, verified footage and TTS files are reused on retry; partial or
    corrupted files are regenerated. FFmpeg output is always rebuilt locally.
    """
    if not isinstance(job, dict):
        raise NeonRenderQCError("Job queue harus berupa objek")
    job_id = job.get("job_id")
    if not isinstance(job_id, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", job_id):
        raise NeonRenderQCError("job_id tidak valid")
    topic = job.get("topic", "")
    pillar = job.get("pillar", "")
    age = job.get("age", "2-5 tahun")
    if not isinstance(topic, str) or not isinstance(pillar, str) or not isinstance(age, str):
        raise NeonRenderQCError("topic, pillar, dan age harus berupa teks")

    guard.assert_active()
    source_file = Path(sumber_path) if sumber_path else ROOT / "config/sumber.json"
    music_file = Path(musik_path) if musik_path else ROOT / "musik/licenses.json"
    base_work = Path(work_root) if work_root else ROOT / ".kerja-neon"
    music_dir = ROOT / "musik"
    sources = _read_json(source_file)
    licenses = _read_json(music_file)
    music_id = os.environ.get("MUSIC_ID", "")
    if not isinstance(licenses, dict) or not music_id or music_id not in licenses:
        raise NeonRenderQCError("MUSIC_ID harus menunjuk entri lisensi musik yang tersedia")

    workdir = base_work / job_id
    checkpoint_path = workdir / ".render-checkpoint.json"
    if workdir.exists() and any(workdir.iterdir()) and not checkpoint_path.is_file():
        raise NeonRenderQCError(
            "Workdir berisi artefak tanpa checkpoint; pemulihan otomatis ditolak"
        )
    workdir.mkdir(parents=True, exist_ok=True)

    chain = bangun_rantai()
    if not chain:
        raise NeonRenderQCError("Tidak ada LLM provider aktif")
    cache = ROOT / ".cache" / "llm"
    writer = _LeaseBoundRouter(Router(chain, cache), guard)
    reviewer_chain = chain[::-1] if len(chain) > 1 else chain
    reviewer = _LeaseBoundRouter(Router(reviewer_chain, cache), guard)

    # Avoid loading or depending on Drive manifests. The queue job is the
    # identity boundary; prior-title de-duplication is intentionally omitted.
    guard.assert_active()
    brief = teliti(writer, sources, topic, pillar, age, judul_terbaru(()))
    guard.assert_active()
    writing_context = (
        brief["topik"] + "\\nSudut bahasan: " + brief["sudut_bahasan"]
        + "\\nPoin dari sumber terkurasi: "
        + json.dumps(brief["poin_berdasar_sumber"], ensure_ascii=False)
        + "\\nHindari: "
        + json.dumps(brief.get("hal_yang_harus_dihindari", []), ensure_ascii=False)
    )
    guarded = jaga_skrip(
        writer, reviewer, job_id, writing_context, brief["pilar"],
        brief["usia"], sources,
    )
    guard.assert_active()
    script = guarded["skrip"]
    if not isinstance(script, dict) or script.get("id") != job_id:
        raise NeonRenderQCError("ID skrip hasil QA tidak cocok dengan job queue")
    fingerprint_payload = {
        "script": script, "music_id": music_id, "licenses": licenses, "font": font,
    }
    fingerprint = hashlib.sha256(
        json.dumps(fingerprint_payload, ensure_ascii=False, sort_keys=True,
                   separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    checkpoint = JobCheckpoint(
        checkpoint_path, job_id=job_id, fingerprint=fingerprint, guard=guard,
    )

    tts_chain = [
        ("edge_tts", edge_tts_sintesis),
        ("google_cloud_tts", google_cloud_tts_sintesis),
    ]
    produced = produksi_video(
        script, workdir, music_id, licenses, cari_klip, unduh, tts_chain,
        folder_musik=music_dir, font=font, before_effect=guard.assert_active,
        checkpoint=checkpoint,
    )
    guard.assert_active()
    qc = periksa_video(produced["video_path"])
    subtitle = workdir / "sub.ass"
    if not subtitle.is_file() or subtitle.stat().st_size == 0:
        raise NeonRenderQCError("Subtitle ASS tidak ditemukan atau kosong")
    qc["subtitle_ass"] = True
    guard.assert_active()

    production = dict(produced["production"])
    production.update({
        "script_sha256": guarded["script_sha256"],
        "llm_provider": guarded["penulis"],
        "research_provider": brief["penyedia"],
        "qa": guarded["qa"],
        "qc_teknis": qc,
        "riset": {
            "sudut_bahasan": brief["sudut_bahasan"],
            "poin_berdasar_sumber": brief["poin_berdasar_sumber"],
            "hal_yang_harus_dihindari": brief.get("hal_yang_harus_dihindari", []),
        },
    })
    manifest = {
        "id": job_id,
        "title": script["judul"],
        "stage": "arsip",
        "status": "ok",
        "note": "Produksi dan QC lolos; artefak disiapkan untuk handoff terpisah",
        "updated_at": datetime.now(WIB).isoformat(timespec="seconds"),
        "production": production,
        "script": script,
    }
    video_path = Path(produced["video_path"]).resolve()
    if not video_path.is_file() or video_path.stat().st_size <= 0:
        raise NeonRenderQCError("Video hasil render tidak ditemukan atau kosong")
    return {
        "video_path": str(video_path),
        "qc_passed": True,
        "manifest": manifest,
        "qc": qc,
    }
