#!/usr/bin/env python3
"""Fetch the reviewed lightweight CC0 variants of the two office avatars."""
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
MAX_GLB_BYTES = 8 * 1024 * 1024
UA = "KantorVirtualParenting-LightAvatarFetcher/1.0"


def get(url: str, limit: int) -> bytes:
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or parsed.hostname not in {"grab3d.com", "www.grab3d.com"}:
        raise ValueError(f"Refusing non-Grab3D URL: {url}")
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as response:
        final = urllib.parse.urlsplit(response.geturl())
        if final.scheme != "https" or final.hostname not in {"grab3d.com", "www.grab3d.com"}:
            raise ValueError(f"Redirect outside Grab3D: {response.geturl()}")
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError(f"Download exceeds {limit} bytes: {url}")
    return data


def find_light_glb(model: dict, slug: str) -> tuple[str, int]:
    files = model.get("files")
    if not isinstance(files, list):
        raise ValueError(f"{slug}: API files array is missing")
    candidates = [
        item for item in files
        if isinstance(item, dict)
        and str(item.get("format", "")).lower() == "glb"
        and str(item.get("variant", "")).lower() == "light"
    ]
    if len(candidates) != 1:
        raise ValueError(f"{slug}: expected exactly one GLB light variant, got {len(candidates)}")
    item = candidates[0]
    raw_url = item.get("url")
    if not raw_url and item.get("file"):
        raw_url = f"/dl/{slug}/{item['file']}"
    if not isinstance(raw_url, str) or not raw_url.strip():
        raise ValueError(f"{slug}: light GLB has no URL")
    url = urllib.parse.urljoin(BASE + "/", raw_url.strip())
    parsed = urllib.parse.urlsplit(url)
    prefix = f"/dl/{slug}/"
    if (parsed.scheme != "https" or parsed.hostname not in {"grab3d.com", "www.grab3d.com"}
            or not parsed.path.startswith(prefix) or parsed.path == prefix):
        raise ValueError(f"{slug}: unexpected light GLB URL: {raw_url!r}")
    return urllib.parse.urlunsplit(("https", "grab3d.com", parsed.path, parsed.query, "")), int(item.get("bytes") or 0)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    report = []
    for slug in APPROVED:
        payload = json.loads(get(f"{BASE}/api/v1/models/{slug}.json", 2 * 1024 * 1024))
        model = payload.get("model", payload)
        if model.get("slug") != slug or model.get("license") != "CC0-1.0":
            raise ValueError(f"{slug}: model identity or CC0 license validation failed")
        url, declared = find_light_glb(model, slug)
        if declared and declared > MAX_GLB_BYTES:
            raise ValueError(f"{slug}: declared light GLB exceeds size cap")
        glb = get(url, MAX_GLB_BYTES)
        if len(glb) < 12 or glb[:4] != b"glTF":
            raise ValueError(f"{slug}: downloaded file is not a binary GLB")
        stem = f"{slug}-light"
        (OUT / f"{stem}.glb").write_bytes(glb)
        package = f"{BASE}/dl/{slug}"
        license_text = get(f"{package}/LICENSE.txt", 128 * 1024)
        manifest_bytes = get(f"{package}/manifest.json", 256 * 1024)
        manifest = json.loads(manifest_bytes)
        (OUT / f"{stem}.LICENSE.txt").write_bytes(license_text)
        (OUT / f"{stem}.manifest.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\\n", encoding="utf-8"
        )
        report.append({"slug": slug, "license": model["license"], "file": f"{stem}.glb",
                       "bytes": len(glb), "variant": "light"})
    (OUT / "LIGHT-ASSET-IMPORT-REPORT.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\\n", encoding="utf-8"
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, urllib.error.URLError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
