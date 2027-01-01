#!/usr/bin/env python3
"""Membuat dan memeriksa status.json versi 2. Hanya memakai pustaka standar (Python 3.11+).

  python tools/status_tool.py build --manifests DIR --run run.json --out status.json
  python tools/status_tool.py validate status.json

Pemeriksaan persetujuan di sini hanya menguji KONSISTENSI catatan pada manifes.
Skrip ini tidak membuktikan siapa yang menyetujui. Publisher tetap harus menghitung
ulang checksum file yang akan diunggah dan memeriksa asal catatan persetujuan.
"""
import argparse, json, os, re, sys, tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

SERVICES = ("groq cerebras mistral gemini openrouter cloudflare cf_flux pollinations "
            "edge_tts gemini_tts local_tts pexels pixabay drive yt_upload yt_analytics").split()
STAGES = ("manajer peneliti penulis penjaga sutradara lisensi pengisi_suara editor "
          "arsip ceo publisher analis").split()
SERVICE_STATES = {"ok", "limited", "down", "nokey", "unknown"}
AGENT_STATES = {"working", "idle", "waiting", "error"}
VIDEO_STATES = {"ok", "waiting", "error", "approved", "rejected", "scheduled", "published", "unknown"}
# status yang hanya boleh berada di tahap tertentu
STATUS_STAGES = {"waiting": {"ceo"}, "approved": {"publisher"}, "scheduled": {"publisher"},
                 "published": {"publisher", "analis"}, "rejected": {"ceo", "arsip"}}
MAX_VIDEOS = 24
SKEW = timedelta(minutes=5)
ISO = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d(\.\d+)?)?(Z|[+-]\d\d:\d\d)", re.ASCII)


class Invalid(Exception):
    pass


def need(cond, msg):
    if not cond:
        raise Invalid(msg)


def when(value, name):
    need(isinstance(value, str) and ISO.fullmatch(value), f"{name}: waktu ISO-8601 dengan zona wajib diisi")
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise Invalid(f"{name}: waktu tidak valid") from None


def one_of(value, allowed, name):
    need(isinstance(value, str) and value in allowed, f"{name}: nilai {value!r} tidak dikenal")


def drive_url(value):
    if not isinstance(value, str):
        return False
    u = urlparse(value)
    return u.scheme == "https" and u.hostname in ("drive.google.com", "docs.google.com")


def check_services(services):
    need(isinstance(services, dict), "services harus objek")
    for sid, s in services.items():
        need(sid in SERVICES, f"services: id {sid!r} tidak dikenal")
        need(isinstance(s, dict), f"services.{sid} harus objek")
        one_of(s.get("state"), SERVICE_STATES, f"services.{sid}.state")
        used = s.get("used")
        need(used is None or (type(used) in (int, float) and 0 <= used <= 1),
             f"services.{sid}.used harus 0 sampai 1 atau null")


def check_agents(agents):
    need(isinstance(agents, dict), "agents harus objek")
    for aid, a in agents.items():
        need(aid in STAGES, f"agents: id {aid!r} tidak dikenal")
        need(isinstance(a, dict), f"agents.{aid} harus objek")
        if "state" in a:
            one_of(a["state"], AGENT_STATES, f"agents.{aid}.state")


def check_video(v, name):
    need(isinstance(v, dict), f"{name} harus objek")
    for key in ("id", "title"):
        need(isinstance(v.get(key), str) and v[key].strip(), f"{name}.{key} wajib diisi")
    one_of(v.get("stage"), STAGES, f"{name}.stage")
    one_of(v.get("status"), VIDEO_STATES, f"{name}.status")
    allowed = STATUS_STAGES.get(v["status"])
    need(allowed is None or v["stage"] in allowed,
         f"{v['id']}: status {v['status']} tidak boleh di tahap {v['stage']}")
    when(v.get("updated_at"), f"{v['id']}.updated_at")
    if v.get("url"):
        need(drive_url(v["url"]), f"{v['id']}.url harus tautan https Google Drive atau Docs")


def check_approval(m):
    """Aturan khusus manifes: video tidak boleh melewati review tanpa keputusan yang cocok."""
    vid, status = m["id"], m["status"]
    video, appr = m.get("video") or {}, m.get("approval") or {}
    past_review = m["stage"] in ("publisher", "analis")
    if status == "waiting" or past_review:
        need(video.get("file_id") and video.get("sha256"), f"{vid}: video.file_id dan video.sha256 wajib")
    if past_review or status == "rejected":
        want = "rejected" if status == "rejected" else "approved"
        need(appr.get("decision") == want, f"{vid}: butuh approval.decision = {want}")
        need(appr.get("decided_by"), f"{vid}: approval.decided_by wajib")
        when(appr.get("decided_at"), f"{vid}.approval.decided_at")
        need(video.get("file_id") and video.get("sha256")
             and appr.get("file_id") == video["file_id"] and appr.get("sha256") == video["sha256"],
             f"{vid}: keputusan tidak cocok dengan versi video saat ini; tinjau ulang")
        if want == "rejected":
            need(appr.get("reason"), f"{vid}: penolakan wajib punya alasan")
    if status == "published":
        need(m.get("youtube_id"), f"{vid}: status published wajib punya youtube_id")


def newest_first(videos):
    """Yang menunggu review didahulukan, lalu yang terbaru."""
    return sorted(videos, key=lambda v: (v["status"] != "waiting",
                                         -when(v["updated_at"], "updated_at").timestamp()))


def validate(snap, now=None):
    now = now or datetime.now(timezone.utc)
    need(isinstance(snap, dict), "isi harus objek")
    need(type(snap.get("schema_version")) is int and snap["schema_version"] == 2, "schema_version harus 2")
    updated = when(snap.get("updated_at"), "updated_at")
    need(updated <= now + SKEW, "updated_at berada di masa depan")
    need(when(snap.get("next_run_at"), "next_run_at") > updated, "next_run_at harus setelah updated_at")
    check_services(snap.get("services"))
    missing = [s for s in SERVICES if s not in snap["services"]]
    need(not missing, f"services belum lengkap: {', '.join(missing)}")
    check_agents(snap.get("agents"))
    videos = snap.get("videos")
    need(isinstance(videos, list) and len(videos) <= MAX_VIDEOS, f"videos harus larik berisi maksimal {MAX_VIDEOS}")
    for i, v in enumerate(videos):
        check_video(v, f"videos[{i}]")
    need(len({v["id"] for v in videos}) == len(videos), "videos: id ganda")
    summary = snap.get("summary")
    total = summary.get("waiting_total") if isinstance(summary, dict) else None
    shown = sum(v["status"] == "waiting" for v in videos)
    need(type(total) is int and total >= shown and (total == shown or shown == MAX_VIDEOS),
         "summary.waiting_total tidak cocok dengan videos")
    links = snap.get("links", {})
    need(isinstance(links, dict), "links harus objek")
    if links.get("review_folder"):
        need(drive_url(links["review_folder"]), "links.review_folder harus tautan https Google Drive atau Docs")


def build(manifests, run, now=None):
    now = now or datetime.now(timezone.utc)
    need(isinstance(run, dict), "run.json harus objek")
    seen, uploads, active = set(), set(), []
    for m in manifests:
        check_video(m, "manifes")
        check_approval(m)
        need(m["id"] not in seen, f"{m['id']}: id manifes ganda")
        seen.add(m["id"])
        if m.get("youtube_id"):
            need(m["youtube_id"] not in uploads, f"{m['id']}: youtube_id dipakai dua manifes")
            uploads.add(m["youtube_id"])
        if not m.get("archived"):
            active.append(m)
    check_services(run.get("services", {}))
    check_agents(run.get("agents", {}))
    waiting = sum(m["status"] == "waiting" for m in active)
    # hanya bidang tampilan yang disalin; data persetujuan dan checksum tidak ikut terbit
    public = ("id", "title", "stage", "status", "note", "updated_at", "url")
    videos = [{k: m[k] for k in public if m.get(k)} for m in newest_first(active)[:MAX_VIDEOS]]
    agents = {k: dict(v) for k, v in run.get("agents", {}).items()}
    for aid in ("arsip", "ceo"):  # angka dihitung dari manifes, tidak diketik manual
        agents.setdefault(aid, {})["note"] = f"{waiting} video menunggu review"
    snap = {
        "schema_version": 2,
        "updated_at": now.astimezone(timezone(timedelta(hours=7))).isoformat(timespec="seconds"),
        "next_run_at": run.get("next_run_at"),
        "summary": {"waiting_total": waiting},
        "links": {"review_folder": run["review_folder"]} if run.get("review_folder") else {},
        "services": {s: run.get("services", {}).get(s, {"state": "unknown", "used": None, "note": ""}) for s in SERVICES},
        "agents": agents,
        "videos": videos,
    }
    validate(snap, now)
    return snap


def load(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise Invalid(f"{path}: tidak bisa dibaca ({e})") from None


def write_atomic(path, snap):
    path = Path(path)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(snap, f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.chmod(tmp, 0o644)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--manifests", required=True)
    b.add_argument("--run", required=True)
    b.add_argument("--out", required=True)
    sub.add_parser("validate").add_argument("file")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "build":
            folder = Path(a.manifests)
            need(folder.is_dir(), f"folder manifes tidak ditemukan: {folder}")
            snap = build([load(p) for p in sorted(folder.glob("*.json"))], load(a.run))
            write_atomic(a.out, snap)
            print(f"OK: {a.out} ({len(snap['videos'])} video)")
        else:
            validate(load(a.file))
            print("OK: file valid")
    except Invalid as e:
        print(f"GAGAL: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
