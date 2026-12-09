#!/usr/bin/env python3
"""Structural validator for Albiruni employee GLB exports.

This validates glTF structure and the presence of a usable skinning contract.
It does not certify visual realism, correct weight distribution, deformation
quality, or foot contact; those require Blender pose review and browser tests.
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
        "Typing": ("Typing", "Type"),
        "Talk": ("Talk",),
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


def _accessor(document: dict, index: int, label: str) -> dict:
    accessors = document.get("accessors", [])
    if not isinstance(index, int) or index < 0 or index >= len(accessors):
        raise ValidationError(f"{label} references an invalid accessor")
    return accessors[index]


def validate_skinning(document: dict) -> None:
    """Require a mesh node with valid JOINTS_0/WEIGHTS_0 and inverse bind matrices."""
    nodes = document["nodes"]
    skins = document["skins"]
    if not any(len(skin.get("joints", [])) >= 15 for skin in skins):
        raise ValidationError("no humanoid-like skin with at least 15 joints")

    valid_skinned_mesh = False
    for node in nodes:
        skin_index = node.get("skin")
        mesh_index = node.get("mesh")
        if skin_index is None or mesh_index is None:
            continue
        if not isinstance(skin_index, int) or skin_index < 0 or skin_index >= len(skins):
            raise ValidationError("mesh node references an invalid skin")
        if not isinstance(mesh_index, int) or mesh_index < 0 or mesh_index >= len(document["meshes"]):
            raise ValidationError("skinned node references an invalid mesh")
        skin = skins[skin_index]
        joints = skin.get("joints", [])
        if len(joints) < 15 or any(not isinstance(j, int) or j < 0 or j >= len(nodes) for j in joints):
            raise ValidationError("skin joints must reference at least 15 valid nodes")

        inverse_index = skin.get("inverseBindMatrices")
        if inverse_index is None:
            raise ValidationError("skin is missing inverseBindMatrices")
        inverse = _accessor(document, inverse_index, "inverseBindMatrices")
        if inverse.get("type") != "MAT4" or inverse.get("count", 0) < len(joints):
            raise ValidationError("inverseBindMatrices must be MAT4 with one matrix per joint")

        for primitive in document["meshes"][mesh_index].get("primitives", []):
            attrs = primitive.get("attributes", {})
            if "JOINTS_0" not in attrs or "WEIGHTS_0" not in attrs:
                continue
            joint_attr = _accessor(document, attrs["JOINTS_0"], "JOINTS_0")
            weight_attr = _accessor(document, attrs["WEIGHTS_0"], "WEIGHTS_0")
            if joint_attr.get("type") != "VEC4" or joint_attr.get("componentType") not in (5121, 5123):
                raise ValidationError("JOINTS_0 must use unsigned byte/short VEC4")
            if weight_attr.get("type") != "VEC4":
                raise ValidationError("WEIGHTS_0 must be VEC4")
            weight_type = weight_attr.get("componentType")
            if weight_type != 5126 and not (
                weight_type in (5121, 5123) and weight_attr.get("normalized") is True
            ):
                raise ValidationError("WEIGHTS_0 must be float or normalized unsigned data")
            if joint_attr.get("count") != weight_attr.get("count"):
                raise ValidationError("JOINTS_0 and WEIGHTS_0 accessor counts must match")
            valid_skinned_mesh = True

    if not valid_skinned_mesh:
        raise ValidationError("no skinned mesh node with JOINTS_0 and WEIGHTS_0 attributes")


def validate_glb(path: Path, profile: str | None = None,
                 warn_mib: float = 12, max_mib: float = 24) -> list[str]:
    document, size = read_glb(path)
    for field in ("nodes", "meshes", "skins", "animations", "materials"):
        if not document.get(field):
            raise ValidationError(f"missing required glTF {field}")
    if not any(mesh.get("primitives") for mesh in document["meshes"]):
        raise ValidationError("no mesh primitives found")
    validate_skinning(document)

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
