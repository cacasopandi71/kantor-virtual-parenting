#!/usr/bin/env python3
"""Structural validator for Albiruni employee GLB exports.

This does not certify realism, skin weights, rig deformation, or foot contact;
those require Blender pose review and target-browser testing.
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path

JSON_CHUNK = 0x4E4F534A
CLIP_PROFILES = {
    "production-v1": {
        "Idle": ("Idle", "Idle_Standing"),
        "Walk": ("Walk",),
        "Sit": ("Sit", "Idle_Seated"),
        "Type": ("Type", "Typing"),
        "StandToSit": ("StandToSit",),
        "SitToStand": ("SitToStand",),
    },
    "employee-v1": {
        "Idle_Standing": ("Idle_Standing", "Idle"),
        "Walk": ("Walk",),
        "Idle_Seated": ("Idle_Seated", "Sit"),
        "Typing": ("Typing", "Type"),
        "Review": ("Review",),
        "Talk": ("Talk",),
    },
}


class ValidationError(ValueError):
    """The GLB cannot pass the structural production gate."""


def read_glb(path: Path) -> tuple[dict, int]:
    raw = path.read_bytes()
    if len(raw) < 20:
        raise ValidationError("file is too small to be a GLB")
    magic, version, declared_length = struct.unpack_from("<4sII", raw, 0)
    if magic != b"glTF":
        raise ValidationError("invalid GLB magic; expected glTF")
    if version != 2:
        raise ValidationError(f"unsupported GLB version: {version}")
    if declared_length != len(raw):
        raise ValidationError(
            f"GLB length mismatch: header={declared_length}, actual={len(raw)}"
        )
    chunk_length, chunk_type = struct.unpack_from("<II", raw, 12)
    if chunk_type != JSON_CHUNK or chunk_length % 4 or 20 + chunk_length > len(raw):
        raise ValidationError("invalid first JSON chunk")
    try:
        document = json.loads(
            raw[20:20 + chunk_length].decode("utf-8").rstrip(" \\t\\r\\n\\0")
        )
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValidationError(f"invalid GLB JSON: {exc}") from exc
    if document.get("asset", {}).get("version") != "2.0":
        raise ValidationError("glTF asset.version must be 2.0")
    return document, len(raw)


def validate_glb(path: Path, profile: str | None = None,
                 warn_mib: float = 12, max_mib: float = 24) -> list[str]:
    document, size = read_glb(path)
    for field in ("nodes", "meshes", "skins", "animations", "materials"):
        if not document.get(field):
            raise ValidationError(f"missing required glTF {field}")
    if not any(len(skin.get("joints", [])) >= 15 for skin in document["skins"]):
        raise ValidationError("no humanoid-like skin with at least 15 joints")
    if not any(mesh.get("primitives") for mesh in document["meshes"]):
        raise ValidationError("no mesh primitives found")

    clip_names = {clip.get("name", "") for clip in document["animations"]}
    if profile:
        missing = [
            semantic for semantic, aliases in CLIP_PROFILES[profile].items()
            if not clip_names.intersection(aliases)
        ]
        if missing:
            raise ValidationError("missing animation clips: " + ", ".join(missing))

    for image in document.get("images", []):
        uri = image.get("uri")
        if uri and not uri.startswith("data:"):
            raise ValidationError(f"external image URI is not allowed: {uri}")
        if not uri and "bufferView" not in image:
            raise ValidationError("image must be embedded as data URI or bufferView")

    if size > max_mib * 1024 * 1024:
        raise ValidationError(f"file exceeds hard size limit ({max_mib:g} MiB)")
    warnings = []
    if size > warn_mib * 1024 * 1024:
        warnings.append(f"file exceeds target size ({warn_mib:g} MiB)")
    return warnings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("glb", type=Path)
    parser.add_argument("--profile", choices=sorted(CLIP_PROFILES))
    parser.add_argument("--warn-mib", type=float, default=12)
    parser.add_argument("--max-mib", type=float, default=24)
    args = parser.parse_args(argv)
    try:
        warnings = validate_glb(args.glb, args.profile, args.warn_mib, args.max_mib)
    except (OSError, ValidationError) as exc:
        print(f"REJECTED: {exc}", file=sys.stderr)
        return 1
    print(f"STRUCTURE OK: {args.glb} ({args.glb.stat().st_size} bytes)")
    for warning in warnings:
        print(f"WARNING: {warning}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
