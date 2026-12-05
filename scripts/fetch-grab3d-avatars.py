#!/usr/bin/env python3
"""Fetch explicitly approved CC0 rigged avatar assets from Grab3D.

Only the two reviewed slugs are accepted. The script downloads GLB plus the
publisher's LICENSE.txt and manifest.json, validates the package, and writes
assets into public/assets/avatars/grab3d/.
"""
from __future__ import annotations

import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

BASE = "https://grab3d.com"
APPROVED = {
    "business-woman": "business-woman",
    "man-in-t-shirt": "man-in-t-shirt",
}
OUT = Path("public/assets/avatars/grab3d")
MAX_GLB_BYTES = 20 * 1024 * 1024
USER_AGENT = "KantorVirtualParenting-AvatarAssetFetcher/1.0"


def get(url: str, limit: int = MAX_GLB_BYTES) -> bytes:
    if not url.startswith(BASE + "/"):
        raise ValueError(f"Refusing URL outside Grab3D: {url}")
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=60) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError(f"Response exceeds {limit} bytes: {url}")
    return data


def find_glb(model: dict, slug: str) -> tuple[str, int]:
    rig = model.get("rigged")
    files = rig.get("files") if isinstance(rig, dict) else None
    if isinstance(files, dict):
        files = [dict(value, format=key) if isinstance(value, dict) else value
                 for key, value in files.items()]
    if not isinstance(files, list):
        raise ValueError(f"{slug}: rigged.files missing or unsupported")

    candidates = [item for item in files if isinstance(item, dict)
                  and str(item.get("format", "")).lower() == "glb"]
    if not candidates:
        raise ValueError(f"{slug}: no rigged GLB listed by API")
    item = candidates[0]
    url = item.get("url")
    if not url and item.get("file"):
        url = f"{BASE}/dl/{slug}/{item['file']}"
    if not isinstance(url, str) or not url.startswith(f"{BASE}/dl/{slug}/"):
        raise ValueError(f"{slug}: unexpected rigged GLB URL")
    size = int(item.get("bytes") or 0)
    return url, size


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    summary = []
    for slug, folder in APPROVED.items():
        api_url = f"{BASE}/api/v1/models/{slug}.json"
        payload = json.loads(get(api_url, 2 * 1024 * 1024))
        model = payload.get("model", payload)
        if model.get("slug") != slug:
            raise ValueError(f"Unexpected API model for {slug}")
        if model.get("license") != "CC0-1.0":
            raise ValueError(f"{slug}: license is not explicitly CC0-1.0")
        url, declared_size = find_glb(model, slug)
        if declared_size and declared_size > MAX_GLB_BYTES:
            raise ValueError(f"{slug}: declared GLB size exceeds mobile-safe cap")
        glb = get(url)
        if len(glb) < 12 or glb[:4] != b"glTF":
            raise ValueError(f"{slug}: response is not a binary GLB")
        (OUT / f"{folder}.rigged.glb").write_bytes(glb)

        package_base = f"{BASE}/dl/{slug}"
        license_text = get(f"{package_base}/LICENSE.txt", 128 * 1024)
        manifest_bytes = get(f"{package_base}/manifest.json", 256 * 1024)
        manifest = json.loads(manifest_bytes)
        (OUT / f"{folder}.LICENSE.txt").write_bytes(license_text)
        (OUT / f"{folder}.manifest.json").write_bytes(
            json.dumps(manifest, indent=2, ensure_ascii=False).encode("utf-8") + b"\n"
        )
        summary.append({
            "slug": slug,
            "license": model["license"],
            "file": f"{folder}.rigged.glb",
            "bytes": len(glb),
            "animations": (model.get("rigged") or {}).get("animations", []),
        })

    (OUT / "ASSET-IMPORT-REPORT.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, urllib.error.URLError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
