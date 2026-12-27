"""Export QC-passed FFmpeg jobs as self-contained Remotion parity bundles.

The exporter is read-only with respect to production outputs: it copies an allowlisted
set of assets, records provenance and SHA-256 digests, and never uploads or publishes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import zipfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def inside_root(path: Path) -> Path:
    if path.is_symlink():
        raise ValueError(f"Symlink assets are not allowed: {path}")
    resolved = path.resolve(strict=True)
    resolved.relative_to(ROOT.resolve())
    if not resolved.is_file():
        raise ValueError(f"Asset must be a regular file inside repository: {path}")
    return resolved


def copy_asset(source: Path, destination: Path, bundle_root: Path, records: list[dict], label: str) -> None:
    source = inside_root(source)
    if source.stat().st_size <= 0:
        raise ValueError(f"Empty asset: {source}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)
    records.append({
        "role": label,
        "path": destination.relative_to(bundle_root).as_posix(),
        "size_bytes": destination.stat().st_size,
        "sha256": sha256(destination),
    })


def export_job(manifest_path: Path, output_root: Path, music_catalog: dict) -> dict:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    job_id = manifest.get("id")
    if not isinstance(job_id, str) or not job_id or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-" for c in job_id):
        raise ValueError(f"Invalid job id in {manifest_path}")
    if manifest.get("status") not in ("waiting", "ok") or manifest.get("stage") not in ("ceo", "arsip"):
        raise ValueError(f"Manifest is not a completed QC/review job: {job_id}")
    production = manifest.get("production") or {}
    renderer = production.get("renderer") or manifest.get("renderer") or manifest.get("video", {}).get("renderer")
    if renderer and str(renderer).lower() != "ffmpeg":
        raise ValueError(f"Only FFmpeg production renders can be exported: {job_id} ({renderer})")
    clips = production.get("clips")
    if not isinstance(clips, list) or not clips:
        raise ValueError(f"Manifest has no footage provenance: {job_id}")
    music_id = production.get("music_id")
    no_music = music_id in (None, "", "none-no-background-music")
    music_entry = None if no_music else music_catalog.get(music_id)
    if not no_music and music_entry is None:
        raise ValueError(f"Unknown licensed music id for {job_id}: {music_id}")
    workdir = (ROOT / ".kerja" / job_id).resolve()
    workdir.relative_to(ROOT.resolve())
    if not workdir.is_dir():
        raise FileNotFoundError(f"Production workdir not found: {workdir}")

    target = output_root / job_id
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True)
    records: list[dict] = []

    video_candidates = sorted(workdir.glob(f"{job_id}.mp4"))
    if len(video_candidates) != 1:
        raise ValueError(f"Expected one FFmpeg master video for {job_id}")
    copy_asset(video_candidates[0], target / "ffmpeg-master.mp4", target, records, "ffmpeg_master")

    scene_count = len(clips)
    for index in range(scene_count):
        copy_asset(workdir / f"klip{index}.mp4", target / "media" / f"scene-{index+1:02d}-footage.mp4", target, records, "scene_footage")
        copy_asset(workdir / f"suara{index}.mp3", target / "media" / f"scene-{index+1:02d}-narration.mp3", target, records, "scene_narration")

    subtitle = workdir / "sub.ass"
    copy_asset(subtitle, target / "sub.ass", target, records, "subtitle_ass")

    if music_entry is not None:
        music_name = Path(str(music_entry.get("berkas", "")))
        if music_name.is_absolute() or len(music_name.parts) != 1 or music_name.name in ("", ".", ".."):
            raise ValueError(f"Unsafe licensed music filename for {job_id}")
        music_path = ROOT / "musik" / music_name
        copy_asset(music_path, target / "media" / music_name.name, target, records, "licensed_background_music")

    manifest_copy = target / "production-manifest.json"
    manifest_copy.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    records.append({"role": "production_manifest", "path": manifest_copy.name, "size_bytes": manifest_copy.stat().st_size, "sha256": sha256(manifest_copy)})

    script_copy = target / "script.json"
    script_copy.write_text(json.dumps(manifest.get("script") or {}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    records.append({"role": "approved_script_input", "path": script_copy.name, "size_bytes": script_copy.stat().st_size, "sha256": sha256(script_copy)})

    if music_entry is not None:
        license_copy = target / "music-license-entry.json"
        license_copy.write_text(json.dumps({"music_id": music_id, **music_entry}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        records.append({"role": "music_license_evidence", "path": license_copy.name, "size_bytes": license_copy.stat().st_size, "sha256": sha256(license_copy)})

    provenance = {
        "schema_version": 1,
        "job_id": job_id,
        "title": manifest.get("title"),
        "created_or_updated_at": manifest.get("updated_at"),
        "source_renderer": "FFmpeg production pipeline",
        "scene_count": scene_count,
        "tts_provider": production.get("tts_provider"),
        "music_id": music_id,
        "music_license": music_entry,\n        "background_music": "none" if music_entry is None else "licensed_file_included",
        "footage_provenance": clips,
        "credits": production.get("credits"),
        "fact_sources": production.get("sumber_fakta"),
        "technical_qc": production.get("qc_teknis"),
        "assets": records,
        "limitations": [
            "Bundle contains the original local production assets used by the FFmpeg render.",
            "Remotion parity render must use these exact copied assets.",
            "Human review is still required for visual relevance, speech/subtitle alignment, and perceived audio balance.",
        ],
    }
    (target / "bundle-manifest.json").write_text(json.dumps(provenance, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    archive = output_root / f"{job_id}-media-parity-bundle.zip"
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for path in sorted(target.rglob("*")):
            if path.is_file():
                zf.write(path, path.relative_to(output_root))
    return {"job_id": job_id, "archive": str(archive), "assets": len(records), "sha256": sha256(archive)}


def select_manifests(manifests_dir: Path, since_epoch: int) -> list[Path]:
    selected = []
    for path in sorted(manifests_dir.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            updated = datetime.fromisoformat(data["updated_at"]).timestamp()
            production = data.get("production") or {}
            renderer = production.get("renderer") or data.get("renderer") or (data.get("video") or {}).get("renderer")
            eligible = (data.get("status") in ("waiting", "ok") and data.get("stage") in ("ceo", "arsip") and (not renderer or str(renderer).lower() == "ffmpeg"))
            if eligible and updated >= since_epoch:
                selected.append(path)
        except (KeyError, ValueError, OSError, TypeError):
            continue
    return selected


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifests", default="state/manifests")
    parser.add_argument("--music-catalog", default="musik/licenses.json")
    parser.add_argument("--output", default="out/production-media-bundles")
    parser.add_argument("--since-epoch", type=int, required=True)
    args = parser.parse_args()

    manifests_dir = ROOT / args.manifests
    catalog = json.loads((ROOT / args.music_catalog).read_text(encoding="utf-8"))
    output = ROOT / args.output
    output.mkdir(parents=True, exist_ok=True)
    selected = select_manifests(manifests_dir, args.since_epoch)
    if not selected:
        raise SystemExit("No manifests created during this production run; refusing an empty artifact.")

    results = [export_job(path, output, catalog) for path in selected]
    summary = {"schema_version": 1, "bundle_count": len(results), "bundles": results}
    (output / "artifact-index.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
