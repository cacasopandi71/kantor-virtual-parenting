"""Read-only Pixabay audit with tag discovery and fail-closed frame-level shelf verification.

The ranking is a metadata heuristic only. It never approves footage automatically;
every selected clip still requires human visual review.
"""
import json
import os
import re
import subprocess
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://pixabay.com/api/videos/"
OUT = Path("artifacts/pixabay-scene-audit")
MAX_CANDIDATES = 3
SCENE_SPECS = [
    {
        "label": "Cozy reading corner",
        "queries": ["parent child reading book", "mother child storytime", "father daughter reading book"],
        "required_groups": {"parent": {"parent", "mother", "father", "adult"}, "child": {"child", "kid", "kids", "children"}, "reading": {"reading", "read", "storytime"}, "book": {"book", "books", "storybook"}},
        "min_score": 12,
        "weights": {"parent": 2, "mother": 2, "father": 2, "child": 2, "reading": 3, "read": 2, "book": 2, "storytime": 2},
    },
    {
        "label": "Child choosing book",
        "queries": ["child choosing book bookshelf", "kid picking book library", "child selecting picture book"],
        "required_groups": {"child": {"child", "kid", "kids", "children"}, "choosing_action": {"choosing", "choose", "picking", "selecting"}, "book": {"book", "books", "storybook"}},
        "min_score": 13,
        "weights": {"child": 3, "kid": 2, "choosing": 3, "choose": 3, "picking": 3, "selecting": 3, "book": 3, "bookshelf": 2, "library": 1},
    },
    {
        "label": "Bright book shelf",
        "queries": ["child reading books library", "children reading corner", "kids reading nook books"],
        "required_groups": {"bookshelf_context": {"bookshelf", "bookcase", "library", "books"}, "book": {"book", "books", "storybook"}},
        "min_score": 8,
        "weights": {"child": 2, "children": 2, "kids": 2, "reading": 3, "read": 2, "book": 2, "books": 2, "library": 1, "corner": 1, "nook": 1},
    },
    {
        "label": "Parent observing child",
        "queries": [
            "parent watching toddler play independently",
            "mother observing child drawing alone",
            "father watching child building blocks",
            "parent supervising child puzzle activity",
            "mother watching child play with toys",
        ],
        "required_groups": {
            "parent": {"parent", "mother", "father", "adult", "caregiver"},
            "child": {"child", "kid", "kids", "children", "toddler"},
            "independent_activity": {"playing", "play", "drawing", "building", "puzzle", "blocks", "alone", "independent", "exploring"},
        },
        "min_score": 12,
        "weights": {
            "parent": 2, "mother": 2, "father": 2, "adult": 1, "caregiver": 1,
            "child": 2, "kid": 2, "toddler": 2, "watching": 3, "observing": 3,
            "supervising": 3, "playing": 2, "play": 2, "drawing": 2,
            "building": 2, "puzzle": 2, "blocks": 2, "alone": 3,
            "independent": 3, "exploring": 2, "toys": 1,
        },
    },
]


def _tokens(value):
    return set(re.findall(r"[a-z0-9]+", str(value or "").lower()))


def score_candidate(hit, spec):
    """Score Pixabay tags against scene concepts; return score and matched terms."""
    tags = _tokens(hit.get("tags", ""))
    weights = spec["weights"]
    matched = sorted(term for term in weights if term in tags)
    score = sum(weights[term] for term in matched)
    required_groups = spec["required_groups"]
    matched_groups = sorted(
        name for name, synonyms in required_groups.items() if tags & synonyms
    )
    missing_groups = sorted(set(required_groups) - set(matched_groups))
    required_hits = len(matched_groups)
    score += required_hits * 3
    # Query phrase overlap is supplemental evidence, never a substitute for
    # required concepts or human visual review.
    phrase_bonus = sum(2 for q in spec["queries"] if all(t in tags for t in _tokens(q)))
    score += phrase_bonus
    passed_gate = not missing_groups and score >= spec["min_score"]
    return score, matched, required_hits, matched_groups, missing_groups, passed_gate


def rank_candidates(hits, spec):
    """Deduplicate by Pixabay ID and rank by tag match, then safe media quality."""
    ranked = {}
    for hit in hits:
        ident = str(hit.get("id", ""))
        if not ident:
            continue
        score, matched, required_hits, matched_groups, missing_groups, passed_gate = score_candidate(hit, spec)
        current = ranked.get(ident)
        item = {"hit": hit, "score": score, "matched_terms": matched, "required_hits": required_hits,
                "matched_required_groups": matched_groups, "missing_required_groups": missing_groups,
                "passed_gate": passed_gate}
        if current is None or score > current["score"]:
            ranked[ident] = item
    return sorted(
        ranked.values(),
        key=lambda x: (
            x["score"], x["required_hits"],
            max((int(v.get("width") or 0) * int(v.get("height") or 0)
                 for v in (x["hit"].get("videos") or {}).values()), default=0),
        ),
        reverse=True,
    )


def partition_candidates(ranked):
    """Separate candidates that pass all required concept and score gates."""
    accepted, rejected = [], []
    for item in ranked:
        (accepted if item["passed_gate"] else rejected).append(item)
    return accepted, rejected


def has_required_shelf_visual_evidence(candidate_id, manifests, expected_id, expected_frames):
    """Require matching, verified evidence at every required sampled frame."""
    if str(candidate_id) != str(expected_id) or not isinstance(manifests, list):
        return False
    by_frame = {}
    for evidence in manifests:
        if not isinstance(evidence, dict) or evidence.get("verified") is not True:
            continue
        if str(evidence.get("candidate_id")) != str(candidate_id):
            continue
        by_frame[evidence.get("frame_timestamp")] = set(evidence.get("observed_cues") or [])
    required_cues = {"multiple_book_spines", "repeated_horizontal_shelf_lines"}
    return bool(expected_frames) and all(
        frame in by_frame and required_cues <= by_frame[frame]
        for frame in expected_frames
    )

def has_parent_observing_child_evidence(candidate_id, manifests, expected_id, expected_frames):
    """Require frame-specific evidence of a parent observing an independently engaged child."""
    if str(candidate_id) != str(expected_id) or not isinstance(manifests, list):
        return False
    by_frame = {}
    for evidence in manifests:
        if not isinstance(evidence, dict) or evidence.get("verified") is not True:
            continue
        if str(evidence.get("candidate_id")) != str(candidate_id):
            continue
        by_frame[evidence.get("frame_timestamp")] = set(evidence.get("observed_cues") or [])
    required_cues = {"parent_observing_child_independently", "child_independently_engaged"}
    return bool(expected_frames) and all(
        frame in by_frame and required_cues <= by_frame[frame]
        for frame in expected_frames
    )

def fetch_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "albiruni-scene-audit/1.1"})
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
    manifest_dir = Path("evidence/pixabay-visual-manifests")
    expected_shelf_frames = [f"00:00:{second:02d}.000" for second in (0, 2, 4, 6, 8, 10, 11)]
    shelf_manifests = []
    for second in (0, 2, 4, 6, 8, 10, 11):
        manifest_path = manifest_dir / f"bright-book-shelf-122232-{second:02d}s.json"
        if manifest_path.exists():
            shelf_manifests.append(json.loads(manifest_path.read_text(encoding="utf-8")))
    expected_parent_frames = [f"00:00:{second:02d}.000" for second in (0, 2, 4, 6, 8, 10)]
    def load_parent_manifests(candidate_id):
        manifests = []
        for second in (0, 2, 4, 6, 8, 10):
            manifest_path = manifest_dir / "parent-observing-child-{}-{:02d}s.json".format(candidate_id, second)
            if manifest_path.exists():
                manifests.append(json.loads(manifest_path.read_text(encoding="utf-8")))
        return manifests
    report = {
        "mode": "read_only",
        "automatic_semantic_approval": False,
        "ranking_method": "Pixabay metadata ranking plus mandatory frame-level visual review for bookshelf and parent-observing-child scenes",
        "scenes": [],
    }
    thumbs = []

    for index, spec in enumerate(SCENE_SPECS, 1):
        hits = []
        for query in spec["queries"]:
            params = urllib.parse.urlencode({
                "key": key, "q": query[:100], "lang": "en",
                "safesearch": "true", "order": "popular", "per_page": 20,
            })
            payload = fetch_json(f"{API}?{params}")
            for hit in payload.get("hits", []):
                hit["_audit_query"] = query
                hits.append(hit)

        ranked = rank_candidates(hits, spec)
        accepted, rejected = partition_candidates(ranked)
        scene = {
            "index": index, "label": spec["label"], "queries": spec["queries"],
            "ranking_method": "weighted tag-token overlap + required synonym groups + minimum score",
            "minimum_score": spec["min_score"],
            "visual_evidence_required": spec["label"] in ("Bright book shelf", "Parent observing child"),
            "visual_evidence_standard": (
                ["multiple_book_spines", "repeated_horizontal_shelf_lines"] if spec["label"] == "Bright book shelf"
                else ["parent_observing_child_independently", "child_independently_engaged"] if spec["label"] == "Parent observing child"
                else []
            ),
            "required_concept_groups": {k: sorted(v) for k, v in spec["required_groups"].items()},
            "candidates": [],
            "rejected_candidates": [
                {"id": str(item["hit"].get("id", "")), "tags": item["hit"].get("tags", ""),
                 "relevance_score": item["score"],
                 "matched_required_groups": item["matched_required_groups"],
                 "missing_required_groups": item["missing_required_groups"],
                 "passed_gate": False}
                for item in rejected
            ],
        }
        eligible = []
        for item in accepted:
            hit = item["hit"]
            page = hit.get("pageURL", "")
            duration = float(hit.get("duration") or 0)
            if not hit.get("id") or not safe_url(page, "pixabay.com") or duration < 3:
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
                [x for x in renditions if x[3] > x[2]] or renditions, key=lambda x: x[0]
            )
            eligible.append({
                "id": str(hit["id"]), "page_url": page, "creator": hit.get("user"),
                "tags": hit.get("tags", ""), "search_query": hit.get("_audit_query"),
                "duration_seconds": duration, "width": width, "height": height,
                "orientation": "portrait" if height > width else "landscape",
                "license": "Pixabay Content License",
                "license_url": "https://pixabay.com/service/license-summary/",
                "media_url": media_url, "relevance_score": item["score"],
                "matched_terms": item["matched_terms"],
                "required_concepts_matched": item["required_hits"],
                "matched_required_groups": item["matched_required_groups"],
                "missing_required_groups": item["missing_required_groups"],
                "passed_gate": item["passed_gate"],
            })

        scene["rejected_count"] = len(scene["rejected_candidates"])
        scene["metadata_candidate_count"] = len(eligible)
        visual_review_required = spec["label"] in ("Bright book shelf", "Parent observing child")
        scene["visual_review_candidate_count"] = min(len(eligible), MAX_CANDIDATES) if visual_review_required else 0
        scene["accepted_count"] = 0 if visual_review_required else len(eligible)
        scene["fallback_required"] = len(eligible) == 0 or visual_review_required
        if visual_review_required:
            scene["visual_review_status"] = "pending_manual_frame_verification"
            scene["visual_review_note"] = (
                "Tag matches are discovery evidence only. No candidate is accepted until a reviewer "
                "confirms multiple visible book spines and repeated horizontal shelf lines in a named frame."
            )
        for rank, candidate in enumerate(eligible[:MAX_CANDIDATES], 1):
            entry = {k: v for k, v in candidate.items() if k != "media_url"}
            video_path = OUT / f"scene-{index:02d}-candidate-{rank:02d}.mp4"
            thumb_path = OUT / f"scene-{index:02d}-candidate-{rank:02d}.jpg"
            req = urllib.request.Request(candidate["media_url"], headers={"User-Agent": "albiruni-scene-audit/1.1"})
            with urllib.request.urlopen(req, timeout=120) as response, video_path.open("wb") as target:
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
            if visual_review_required:
                if spec["label"] == "Bright book shelf":
                    evidence_ok = has_required_shelf_visual_evidence(
                        entry["id"], shelf_manifests, "122232", expected_shelf_frames
                    )
                    evidence = shelf_manifests
                else:
                    parent_manifests = load_parent_manifests(entry["id"])
                    evidence_ok = has_parent_observing_child_evidence(
                        entry["id"], parent_manifests, entry["id"], expected_parent_frames
                    )
                    evidence = parent_manifests
                entry["visual_evidence_status"] = (
                    "verified" if evidence_ok else
                    "rejected_semantic_mismatch" if spec["label"] == "Parent observing child" and evidence
                    else "pending_manual_frame_verification"
                )
                entry["visual_evidence"] = evidence
                entry["selection_eligible"] = evidence_ok
                if evidence_ok:
                    scene["candidates"].append(entry)
                else:
                    scene.setdefault("visual_review_candidates", []).append(entry)
            else:
                entry["selection_eligible"] = True
                scene["candidates"].append(entry)
            thumbs.append((spec["label"], f"#{rank} · score {candidate['relevance_score']} · {candidate['id']}", thumb_path))
        if visual_review_required:
            scene["accepted_count"] = len(scene["candidates"])
            scene["fallback_required"] = len(scene["candidates"]) == 0
            if spec["label"] == "Bright book shelf":
                required_frames, evidence_count = expected_shelf_frames, len(shelf_manifests)
            else:
                required_frames, evidence_count = expected_parent_frames, len(parent_manifests)
            scene["visual_review_status"] = (
                "verified_all_sampled_frames" if scene["candidates"] else
                "rejected_semantic_mismatch" if spec["label"] == "Parent observing child" and evidence_count
                else "pending_manual_frame_verification"
            )
            scene["visual_evidence_frames_required"] = required_frames
            scene["visual_evidence_frames_reviewed"] = evidence_count
        report["scenes"].append(scene)

    (OUT / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        from PIL import Image, ImageDraw
        cell_w, cell_h, label_h, columns = 360, 270, 58, 3
        rows = max(1, (len(thumbs) + columns - 1) // columns)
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
        "rejected_count": sum(s["rejected_count"] for s in report["scenes"]),
        "fallback_scene_count": sum(1 for s in report["scenes"] if s["fallback_required"]),
        "automatic_semantic_approval": False,
        "report": str(OUT / "report.json"),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
