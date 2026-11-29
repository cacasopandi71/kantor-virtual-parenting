"""Manajer job: membuat identitas job yang aman dan memilih topik tanpa duplikasi literal."""
import re
import uuid
from datetime import datetime, timezone, timedelta


def id_job(now=None):
    now = now or datetime.now(timezone(timedelta(hours=7)))
    return f"{now:%Y%m%d}-{uuid.uuid4().hex[:8]}"


def judul_terbaru(manifests, limit=30):
    rows = sorted(manifests, key=lambda m: m.get("updated_at", ""), reverse=True)
    return [str(m.get("title", "")).strip() for m in rows if m.get("title")][:limit]


def aman_slug(value):
    s = re.sub(r"[^a-z0-9]+", "-", (value or "").lower()).strip("-")
    return s[:48] or "konten-parenting"
