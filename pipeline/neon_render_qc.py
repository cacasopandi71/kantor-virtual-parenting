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
from .production import KUNCI_QA, sha256_skrip
from .script_schema import CFG, periksa_skrip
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



def _valid_research_brief(value: Any, source_ids: set[str], requested_pillar: str) -> bool:
    if not isinstance(value, dict):
        return False
    for key in ("topik", "pilar", "usia", "sudut_bahasan", "penyedia"):
        if not isinstance(value.get(key), str) or not value[key].strip():
            return False
    if value["pilar"] not in CFG["pilar"] or (requested_pillar and value["pilar"] != requested_pillar):
        return False
    points = value.get("poin_berdasar_sumber")
    if not isinstance(points, list) or any(
        not isinstance(point, dict)
        or not isinstance(point.get("teks"), str) or not point["teks"].strip()
        or point.get("sumber_id") not in source_ids
        for point in points
    ):
        return False
    if not isinstance(value.get("hal_yang_harus_dihindari", []), list):
        return False
    if not isinstance(value.get("kata_kunci_visual", []), list):
        return False
    used = value.get("sumber_terpakai", [])
    return isinstance(used, list) and all(
        isinstance(item, dict) and item.get("id") in source_ids for item in used
    )


def _valid_guarded_script(value: Any, job_id: str) -> bool:
    if not isinstance(value, dict) or not isinstance(value.get("skrip"), dict):
        return False
    script = value["skrip"]
    if script.get("id") != job_id or periksa_skrip(script):
        return False
    if value.get("script_sha256") != sha256_skrip(script):
        return False
    qa = value.get("qa")
    if not isinstance(qa, dict):
        return False
    for key in KUNCI_QA:
        score = qa.get(key)
        if type(score) is not int or not 1 <= score <= 5:
            return False
    for key in ("penulis", "penilai"):
        if not isinstance(value.get(key), str) or not value[key].strip():
            return False
    return isinstance(value.get("riwayat"), list)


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
    if workdir.exists():
        uncheckpointed_entries = [
            item for item in workdir.iterdir()
            if item.name != ".preproduction-checkpoint.json"
        ]
        if uncheckpointed_entries and not checkpoint_path.is_file():
            raise NeonRenderQCError(
                "Workdir berisi artefak render tanpa checkpoint; pemulihan otomatis ditolak"
            )
    workdir.mkdir(parents=True, exist_ok=True)

    # Persist research and approved script/QA outputs separately from render
    # artifacts. A retry with identical inputs skips expensive LLM stages.
    request_fingerprint_payload = {
        "job_id": job_id, "topic": topic, "pillar": pillar, "age": age,
        "sources": sources, "script_config": CFG,
    }
    request_fingerprint = hashlib.sha256(
        json.dumps(request_fingerprint_payload, ensure_ascii=False, sort_keys=True,
                   separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    pre_checkpoint = JobCheckpoint(
        workdir / ".preproduction-checkpoint.json",
        job_id=job_id, fingerprint=request_fingerprint, guard=guard,
    )

    source_ids = {item["id"] for item in sources if isinstance(item, dict) and isinstance(item.get("id"), str)}
    brief = pre_checkpoint.get_stage("research")
    guarded = pre_checkpoint.get_stage("guarded_script")

    writer = reviewer = None
    if brief is None or guarded is None:
        chain = bangun_rantai()
        if not chain:
            raise NeonRenderQCError("Tidak ada LLM provider aktif")
        cache = ROOT / ".cache" / "llm"
        writer = _LeaseBoundRouter(Router(chain, cache), guard)
        reviewer_chain = chain[::-1] if len(chain) > 1 else chain
        reviewer = _LeaseBoundRouter(Router(reviewer_chain, cache), guard)

    if brief is None:
        guard.assert_active()
        brief = teliti(writer, sources, topic, pillar, age, judul_terbaru(()))
        guard.assert_active()
        if not _valid_research_brief(brief, source_ids, pillar):
            raise NeonRenderQCError("Research brief tidak lolos validasi sebelum checkpoint")
        pre_checkpoint.set_stage("research", brief)
    elif not _valid_research_brief(brief, source_ids, pillar):
        raise NeonRenderQCError("Checkpoint research tidak valid; pemulihan otomatis ditolak")

    writing_context = (
        brief["topik"] + "\\nSudut bahasan: " + brief["sudut_bahasan"]
        + "\\nPoin dari sumber terkurasi: "
        + json.dumps(brief["poin_berdasar_sumber"], ensure_ascii=False)
        + "\\nHindari: "
        + json.dumps(brief.get("hal_yang_harus_dihindari", []), ensure_ascii=False)
    )
    if guarded is None:
        guard.assert_active()
        guarded = jaga_skrip(
            writer, reviewer, job_id, writing_context, brief["pilar"],
            brief["usia"], sources,
        )
        guard.assert_active()
        if not _valid_guarded_script(guarded, job_id):
            raise NeonRenderQCError("Skrip hasil QA tidak lolos validasi sebelum checkpoint")
        pre_checkpoint.set_stage("guarded_script", guarded)
    elif not _valid_guarded_script(guarded, job_id):
        raise NeonRenderQCError("Checkpoint skrip/QA tidak valid; pemulihan otomatis ditolak")

    script = guarded["skrip"]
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
