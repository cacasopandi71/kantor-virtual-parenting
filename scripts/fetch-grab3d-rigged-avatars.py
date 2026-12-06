#!/usr/bin/env python3
"""Fetch official CC0 rigged Grab3D GLBs for staging; does not change runtime selection."""
from __future__ import annotations

import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

BASE = "https://grab3d.com"
APPROVED = ("business-woman", "man-in-t-shirt")
OUT = Path("public/assets/avatars/grab3d")
MAX_GLB_BYTES = 20 * 1024 * 1024
UA = "KantorVirtualParenting-RiggedAvatarFetcher/1.0"


def get(url: str, limit: int) -> bytes:
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or parsed.hostname not in {"grab3d.com", "www.grab3d.com"}:
        raise ValueError(f"Refusing non-Grab3D URL: {url}")
    request = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(request, timeout=60) as response:
        final = urllib.parse.urlsplit(response.geturl())
        if final.scheme != "https" or final.hostname not in {"grab3d.com", "www.grab3d.com"}:
            raise ValueError(f"Redirect outside Grab3D: {response.geturl()}")
        payload = response.read(limit + 1)
    if len(payload) > limit:
        raise ValueError(f"Download exceeds {limit} bytes: {url}")
    return payload


def rigged_glb(model: dict, slug: str) -> tuple[str, int, list[str]]:
    rigged = model.get("rigged")
    if not isinstance(rigged, dict):
        raise ValueError(f"{slug}: official API does not list a rigged variant")
    animations = rigged.get("animations", [])
    if isinstance(animations, list):
        animation_names = [str(item.get("name", "")) if isinstance(item, dict) else str(item)
                           for item in animations]
    else:
        animation_names = [str(animations)]
    normalized = " ".join(animation_names).lower()
    if "walk" not in normalized or "run" not in normalized:
        raise ValueError(f"{slug}: rigged metadata does not confirm both walk and run clips")
    files = rigged.get("files")
    if isinstance(files, dict):
        candidates = [value for key, value in files.items()
                      if key.lower() == "glb" and isinstance(value, dict)]
    elif isinstance(files, list):
        candidates = [item for item in files if isinstance(item, dict)
                      and str(item.get("format", "")).lower() == "glb"]
    else:
        candidates = []
    if len(candidates) != 1:
        raise ValueError(f"{slug}: expected exactly one rigged GLB in API metadata, got {len(candidates)}")
    item = candidates[0]
    raw_url = item.get("url")
    if not raw_url and item.get("file"):
        raw_url = f"/dl/{slug}-rigged/{item['file']}"
    if not isinstance(raw_url, str) or not raw_url.strip():
        raise ValueError(f"{slug}: rigged GLB URL is missing")
    url = urllib.parse.urljoin(BASE + "/", raw_url.strip())
    parsed = urllib.parse.urlsplit(url)
    expected_prefix = f"/dl/{slug}-rigged/"
    if (parsed.scheme != "https" or parsed.hostname not in {"grab3d.com", "www.grab3d.com"}
            or not parsed.path.startswith(expected_prefix) or parsed.path == expected_prefix):
        raise ValueError(f"{slug}: unexpected rigged GLB URL: {raw_url!r}")
    return urllib.parse.urlunsplit(("https", "grab3d.com", parsed.path, parsed.query, "")), int(item.get("bytes") or 0), animation_names


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    report = []
    for slug in APPROVED:
        payload = json.loads(get(f"{BASE}/api/v1/models/{slug}.json", 2 * 1024 * 1024))
        model = payload.get("model", payload)
        if model.get("slug") != slug or model.get("license") != "CC0-1.0":
            raise ValueError(f"{slug}: model identity or CC0 license validation failed")
        url, declared_bytes, animations = rigged_glb(model, slug)
        if declared_bytes and declared_bytes > MAX_GLB_BYTES:
            raise ValueError(f"{slug}: declared rigged GLB exceeds size cap")
        glb = get(url, MAX_GLB_BYTES)
        if len(glb) < 12 or glb[:4] != b"glTF":
            raise ValueError(f"{slug}: downloaded file is not a binary GLB")
        if declared_bytes and len(glb) != declared_bytes:
            raise ValueError(f"{slug}: downloaded size differs from official API metadata")
        filename = f"{slug}-rigged.glb"
        (OUT / filename).write_bytes(glb)
        report.append({"slug": slug, "license": model["license"], "file": filename,
                       "bytes": len(glb), "variant": "rigged", "animations": animations,
                       "source": url, "runtime_enabled": False})
    (OUT / "RIGGED-ASSET-IMPORT-REPORT.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, urllib.error.URLError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
