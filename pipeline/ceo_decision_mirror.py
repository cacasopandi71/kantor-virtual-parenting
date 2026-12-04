"""Verify the existing GitHub-manifest CEO HMAC before creating a Neon mirror.

This module is deliberately database- and network-free. It does not authorize
publishing; the YouTube publisher retains its independent approval gate.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import re
from datetime import datetime
from typing import Any

from pipeline.queue import QueueError

_EVENT_FIELDS = (
    "content_id", "decision", "decided_at", "decided_by", "file_id",
    "manifest_file_id", "method", "sha256",
)
_HEX_256 = re.compile(r"^[a-f0-9]{64}$")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _canonical(value: dict[str, Any]) -> bytes:
    # Matches api/ceo-approve.mjs canonical(): sorted object keys and compact
    # JSON. The signed event currently contains strings only.
    try:
        encoded = json.dumps(
            value, ensure_ascii=False, allow_nan=False,
            sort_keys=True, separators=(",", ":"),
        )
    except (TypeError, ValueError) as exc:
        raise QueueError("Event persetujuan tidak valid", code="INVALID_SOURCE_RECEIPT") from exc
    return encoded.encode("utf-8")


def build_verified_ceo_receipt(
    manifest: dict[str, Any],
    *,
    signing_secret: str,
    expected_ceo_email: str,
) -> dict[str, Any]:
    """Verify a GitHub manifest's existing dashboard HMAC and return mirror data.

    Caller must load the manifest from the trusted GitHub repository/branch.
    This function verifies the signature and package binding, but deliberately
    does not fetch GitHub, Drive, or Neon and cannot establish publication
    permission.
    """
    if not isinstance(manifest, dict):
        raise QueueError("Manifes harus berupa objek", code="INVALID_SOURCE_RECEIPT")
    if not isinstance(signing_secret, str) or len(signing_secret.encode("utf-8")) < 32:
        raise QueueError("Secret HMAC tidak tersedia/terlalu pendek", code="CONFIG_MISSING")
    expected = expected_ceo_email.strip().lower() if isinstance(expected_ceo_email, str) else ""
    if not _EMAIL.fullmatch(expected):
        raise QueueError("Allowlist email CEO tidak valid", code="CONFIG_INVALID")

    approval = manifest.get("approval")
    video = manifest.get("video")
    manifest_drive = manifest.get("manifest_drive")
    if not isinstance(approval, dict) or not isinstance(video, dict) or not isinstance(manifest_drive, dict):
        raise QueueError("Bukti persetujuan atau paket tidak lengkap", code="INVALID_SOURCE_RECEIPT")

    event = {field: approval.get(field) for field in _EVENT_FIELDS}
    if (
        not isinstance(manifest.get("id"), str) or not manifest["id"].strip()
        or event["content_id"] != manifest["id"]
        or manifest.get("status") != "approved"
        or manifest.get("stage") != "publisher"
        or event["decision"] != "approved"
        or event["method"] != "dashboard"
        or not isinstance(event["decided_by"], str)
        or event["decided_by"].strip().lower() != expected
        or not isinstance(event["decided_at"], str)
        or not isinstance(event["file_id"], str) or not event["file_id"].strip()
        or not isinstance(event["manifest_file_id"], str) or not event["manifest_file_id"].strip()
        or not isinstance(event["sha256"], str) or not _HEX_256.fullmatch(event["sha256"])
    ):
        raise QueueError("Identitas CEO/keputusan/paket tidak cocok", code="INVALID_SOURCE_RECEIPT")

    try:
        timestamp = datetime.fromisoformat(event["decided_at"].replace("Z", "+00:00"))
        if timestamp.tzinfo is None or timestamp.utcoffset() is None:
            raise ValueError("timestamp must include timezone")
    except (TypeError, ValueError) as exc:
        raise QueueError("Timestamp keputusan sumber tidak valid", code="INVALID_SOURCE_RECEIPT") from exc

    if (
        event["file_id"] != video.get("file_id")
        or event["manifest_file_id"] != manifest_drive.get("file_id")
        or event["sha256"] != video.get("sha256")
    ):
        raise QueueError("Bukti persetujuan tidak terikat pada paket saat ini", code="SOURCE_PACKAGE_MISMATCH")

    supplied = approval.get("signature")
    if not isinstance(supplied, str) or not _HEX_256.fullmatch(supplied):
        raise QueueError("Tanda tangan HMAC tidak valid", code="INVALID_SOURCE_SIGNATURE")
    expected_signature = hmac.new(
        signing_secret.encode("utf-8"), _canonical(event), hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(expected_signature, supplied):
        raise QueueError("Tanda tangan HMAC sumber tidak cocok", code="INVALID_SOURCE_SIGNATURE")

    # Signature is the stable identity of this exact signed source event.
    # The idempotency key additionally binds the canonical event bytes.
    source_event_hash = hashlib.sha256(_canonical(event)).hexdigest()
    source_decision_id = hashlib.sha256(
        b"kvp-ceo-manifest-decision-v1\0" + supplied.encode("ascii")
    ).hexdigest()
    idempotency_key = "ceo-manifest-v1:" + source_event_hash

    return {
        "source_system": "github_manifest_hmac",
        "source_decision_id": source_decision_id,
        "idempotency_key": idempotency_key,
        "source_event_sha256": source_event_hash,
        "source_signature_sha256": hashlib.sha256(supplied.encode("ascii")).hexdigest(),
        "content_id": event["content_id"],
        "decision": event["decision"],
        "authenticated_actor": expected,
        "source_actor": event["decided_by"],
        "source_decided_at": timestamp.isoformat(),
        "video_file_id": event["file_id"],
        "manifest_file_id": event["manifest_file_id"],
        "package_sha256": event["sha256"],
        "method": event["method"],
    }
