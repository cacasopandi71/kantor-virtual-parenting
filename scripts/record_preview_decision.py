"""Catat keputusan CEO setelah tindakan manual di YouTube Studio diverifikasi read-only."""
import argparse
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from pipeline.review import simpan_manifes
from pipeline.youtube import YouTubeNyata


class KeputusanPreviewTidakSah(RuntimeError):
    pass


def catat_keputusan(manifest, decision, actor, youtube_status, now):
    if decision not in ("approved", "rejected"):
        raise KeputusanPreviewTidakSah("Keputusan harus approved atau rejected.")
    if not isinstance(actor, str) or not actor.strip():
        raise KeputusanPreviewTidakSah("Identitas aktor GitHub tidak tersedia.")
    preview = manifest.get("preview_upload") or {}
    yid = manifest.get("youtube_id")
    if preview.get("status") != "selesai" or not isinstance(yid, str) or not yid.strip():
        raise KeputusanPreviewTidakSah("Video preview belum selesai diunggah dan diverifikasi PRIVATE.")
    existing = manifest.get("preview_decision")
    if isinstance(existing, dict):
        if existing.get("decision") == decision and existing.get("youtube_id") == yid:
            return manifest, "sudah_dicatat"
        raise KeputusanPreviewTidakSah("Keputusan sebelumnya sudah tercatat dan tidak dapat ditimpa.")

    if decision == "approved":
        if not isinstance(youtube_status, dict):
            raise KeputusanPreviewTidakSah("Video tidak ditemukan; persetujuan tidak dapat dicatat.")
        if (
            youtube_status.get("privasi") != "public"
            or youtube_status.get("unggah") not in ("uploaded", "processed")
            or youtube_status.get("pemrosesan") != "succeeded"
        ):
            raise KeputusanPreviewTidakSah("Ubah video menjadi PUBLIC di YouTube Studio terlebih dahulu; status belum dapat diverifikasi.")
        verified_state = "public"
    else:
        if youtube_status is not None:
            raise KeputusanPreviewTidakSah("Hapus video melalui YouTube Studio terlebih dahulu; video masih ditemukan.")
        verified_state = "deleted"

    updated = dict(
        manifest,
        preview_decision={
            "decision": decision,
            "decided_at": now,
            "decided_by": actor.strip(),
            "method": "manual_youtube_studio",
            "youtube_id": yid,
            "verified_state": verified_state,
            "verified_at": now,
        },
        note=(
            "CEO menyetujui preview; status PUBLIC diverifikasi melalui YouTube read-only."
            if decision == "approved"
            else "CEO menolak preview; penghapusan video diverifikasi melalui YouTube read-only."
        ),
        updated_at=now,
    )
    return updated, "dicatat"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Catat keputusan CEO untuk video YouTube PRIVATE preview.")
    ap.add_argument("--content-id", required=True)
    ap.add_argument("--decision", choices=("approved", "rejected"), required=True)
    ap.add_argument("--manifests", default="state/manifests")
    args = ap.parse_args(argv)

    actor = os.environ.get("GITHUB_ACTOR", "")
    if actor != "cacasopandi71":
        raise SystemExit("Aktor workflow tidak diizinkan.")
    path = Path(args.manifests) / f"{args.content_id}.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    yt = YouTubeNyata(
        os.environ.get("YT_CLIENT_ID"),
        os.environ.get("YT_CLIENT_SECRET"),
        os.environ.get("YT_REFRESH_TOKEN"),
        os.environ.get("YT_EXPECTED_CHANNEL_ID"),
    )
    status = yt.status(manifest.get("youtube_id")) if manifest.get("youtube_id") else None
    now = datetime.now(timezone(timedelta(hours=7))).isoformat(timespec="seconds")
    updated, action = catat_keputusan(manifest, args.decision, actor, status, now)
    if action == "dicatat":
        simpan_manifes(path, updated)
    print(f"Keputusan CEO: {action}; decision={args.decision}; verified_state={(updated.get('preview_decision') or {}).get('verified_state', '')}")


if __name__ == "__main__":
    main()
