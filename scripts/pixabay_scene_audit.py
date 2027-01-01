"""Read-only Pixabay semantic footage audit; never modifies production manifests or uploads."""
import json
import os
import re
import subprocess
import urllib.parse
import urllib.request
from pathlib import Path

from pipeline.footage_queries import perluas_query_visual

API = "https://pixabay.com/api/videos/"
SCENES = [
    "Cozy reading corner",
    "Child choosing book",
    "Bright book shelf",
    "Parent observing child",
]
OUT = Path("artifacts/pixabay-scene-audit")
MAX_CANDIDATES = 3


def fetch_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "albiruni-scene-audit/1.0"})
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.load(response)


def safe_url(value, host):
    parsed = urllib.parse.urlparse(str(value or ""))
    return (parsed.scheme == "https" and parsed.hostname == host
            and not parsed.username and not parsed.password
            and parsed.port in (None, 443))


def main():
    key = os.environ.get("PIXABAY_API_KEY", "").strip()
    if not key:
        raise SystemExit("PIXABAY_API_KEY secret is unavailable; no requests were made.")
    OUT.mkdir(parents=True, exist_ok=True)
    report = {"mode": "read_only", "automatic_semantic_approval": False, "scenes": []}
    thumbs = []

    for index, label in enumerate(SCENES, 1):
        query = perluas_query_visual(label)
        params = urllib.parse.urlencode({
            "key": key, "q": query[:100], "lang": "en",
            "safesearch": "true", "order": "popular", "per_page": 20,
        })
        payload = fetch_json(f"{API}?{params}")
        candidates = []
        for hit in payload.get("hits", []):
            page = hit.get("pageURL", "")
            if not safe_url(page, "pixabay.com"):
                continue
            duration = float(hit.get("duration") or 0)
            if duration < 3:
                continue
            renditions = []
            for rendition in (hit.get("videos") or {}).values():
                url = rendition.get("url")
                width, height = int(rendition.get("width") or 0), int(rendition.get("height") or 0)
                if safe_url(url, "cdn.pixabay.com") and width > 0 and height > 0:
                    renditions.append((width * height, url, width, height))
            if not renditions:
                continue
            _, media_url, width, height = max(
                [x for x in renditions if x[3] > x[2]] or renditions,
                key=lambda x: x[0],
            )
            candidates.append({
                "id": str(hit.get("id", "")), "page_url": page,
                "creator": hit.get("user"), "duration_seconds": duration,
                "width": width, "height": height, "orientation": "portrait" if height > width else "landscape",
                "license": "Pixabay Content License",
                "license_url": "https://pixabay.com/service/license-summary/",
                "media_url": media_url,
            })
        scene = {"index": index, "label": label, "query": query, "candidates": []}
        for rank, candidate in enumerate(candidates[:MAX_CANDIDATES], 1):
            entry = {k: v for k, v in candidate.items() if k != "media_url"}
            video_path = OUT / f"scene-{index:02d}-candidate-{rank:02d}.mp4"
            thumb_path = OUT / f"scene-{index:02d}-candidate-{rank:02d}.jpg"
            req = urllib.request.Request(candidate["media_url"], headers={"User-Agent": "albiruni-scene-audit/1.0"})
            with urllib.request.urlopen(req, timeout=120) as response, video_path.open("wb") as target:
                final = urllib.parse.urlparse(response.geturl())
                if not safe_url(response.geturl(), "cdn.pixabay.com"):
                    raise RuntimeError("Video redirect escaped the approved Pixabay CDN.")
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    target.write(chunk)
            subprocess.run([
                "ffmpeg", "-y", "-ss", str(min(2, max(0, candidate["duration_seconds"] / 3))),
                "-i", str(video_path), "-frames:v", "1", "-vf", "scale=360:-1",
                str(thumb_path),
            ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            entry["local_video"] = video_path.name
            entry["thumbnail"] = thumb_path.name
            scene["candidates"].append(entry)
            thumbs.append((label, f"#{rank} · Pixabay {candidate['id']}", thumb_path))
        report["scenes"].append(scene)

    (OUT / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        from PIL import Image, ImageDraw
        cell_w, cell_h, label_h = 360, 270, 58
        columns = 3
        rows = max(1, sum(len(s["candidates"]) for s in report["scenes"]))
        sheet = Image.new("RGB", (columns * cell_w, rows * (cell_h + label_h)), "white")
        draw = ImageDraw.Draw(sheet)
        for i, (scene_label, caption, path) in enumerate(thumbs):
            image = Image.open(path).convert("RGB")
            image.thumbnail((cell_w, cell_h))
            x, y = (i % columns) * cell_w, (i // columns) * (cell_h + label_h)
            sheet.paste(image, (x, y))
            draw.text((x + 6, y + cell_h + 5), scene_label[:48], fill="black")
            draw.text((x + 6, y + cell_h + 25), caption, fill="black")
        sheet.save(OUT / "contact-sheet.jpg", quality=88)
    except ImportError:
        print("Pillow unavailable; individual thumbnails and report are still saved.")
    print(json.dumps({
        "scene_count": len(report["scenes"]),
        "candidate_count": sum(len(s["candidates"]) for s in report["scenes"]),
        "automatic_semantic_approval": False,
        "report": str(OUT / "report.json"),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
