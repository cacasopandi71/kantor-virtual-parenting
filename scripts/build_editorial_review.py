"""Build a human-review gate for scene/footage relevance in parity artifacts.

This intentionally does not claim machine-verified semantic relevance: the bundle
contains provenance and script keywords, but no trusted visual-understanding score.
"""
import json
import re
import sys
from pathlib import Path


def _scene_number(path):
    match = re.search(r"(\\d+)", Path(path).stem)
    if not match:
        raise ValueError(f"Scene footage has no numeric index: {path}")
    return int(match.group(1))


def build_editorial_review(script, bundle):
    scenes = script.get("adegan")
    assets = bundle.get("assets")
    provenance = bundle.get("footage_provenance")
    if not isinstance(scenes, list) or not scenes:
        raise ValueError("Script must contain at least one scene")
    if not isinstance(assets, list) or not isinstance(provenance, list):
        raise ValueError("Bundle must include assets and footage_provenance")
    footage = sorted(
        (a for a in assets if a.get("role") == "scene_footage"),
        key=lambda a: _scene_number(a.get("path", "")),
    )
    if len(footage) != len(scenes) or len(provenance) != len(scenes):
        raise ValueError("Scene count, footage count, and provenance count must match")

    items = []
    for index, (scene, asset, source) in enumerate(zip(scenes, footage, provenance), 1):
        keyword = str(scene.get("kata_kunci_visual", "")).strip()
        narration = str(scene.get("narasi", "")).strip()
        if not keyword or not narration:
            raise ValueError(f"Scene {index} is missing visual keywords or narration")
        if not source.get("provider") or not source.get("id") or not str(source.get("url", "")).startswith("https://"):
            raise ValueError(f"Scene {index} has incomplete footage provenance")
        items.append({
            "scene": index,
            "visual_keyword": keyword,
            "narration": narration,
            "footage_asset": asset.get("path"),
            "source": {
                "provider": source.get("provider"),
                "id": source.get("id"),
                "url": source.get("url"),
                "creator": source.get("pembuat"),
                "license": source.get("lisensi"),
                "license_url": source.get("license_url"),
            },
            "review_status": "pending_human_review",
            "checks": {
                "visual_matches_script_keyword": None,
                "matches_parenting_context": None,
                "appropriate_for_target_age": None,
                "usable_crop_and_image_quality": None,
            },
        })
    return {
        "schema_version": 1,
        "job_id": bundle.get("job_id"),
        "title": script.get("judul"),
        "automated_validation": {
            "scene_count_matches": True,
            "footage_provenance_present": True,
            "semantic_relevance_verified": False,
        },
        "review_policy": "A human reviewer must inspect every scene before editorial approval. Metadata presence is not proof of visual relevance.",
        "scenes": items,
        "overall_status": "pending_human_review",
    }


def main(argv):
    if len(argv) != 4:
        raise SystemExit("Usage: build_editorial_review.py <script.json> <bundle-manifest.json> <output.json>")
    script = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    bundle = json.loads(Path(argv[2]).read_text(encoding="utf-8"))
    result = build_editorial_review(script, bundle)
    Path(argv[3]).write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8")
    print(f"Editorial review checklist created: {len(result['scenes'])} scenes; human review pending")


if __name__ == "__main__":
    main(sys.argv)
