"""Read-only loader for authoritative CEO manifests from GitHub main.

This is a backend-only integration. It never accepts a caller-supplied URL,
repository, branch, or manifest body, and it performs no writes.
"""
from __future__ import annotations

import base64
import json
import os
import re
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

_REPOSITORY = "cacasopandi71/kantor-virtual-parenting"
_BRANCH = "main"
_API_ROOT = "https://api.github.com"
_CONTENT_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,119}$")


def load_authoritative_ceo_manifest(
    content_id: str,
    *,
    token: str | None = None,
    opener: Any = urlopen,
) -> dict[str, Any]:
    """Fetch one manifest from the fixed authoritative GitHub repository/main.

    `opener` is an internal test seam; production callers must use the default
    urllib opener. The returned object includes manifest, blob SHA and source.
    """
    if not isinstance(content_id, str) or not _CONTENT_ID.fullmatch(content_id):
        raise ValueError("INVALID_CONTENT_ID")
    credential = token if token is not None else os.getenv("GITHUB_ACTIONS_TOKEN", "")
    if not isinstance(credential, str) or not credential.strip():
        raise RuntimeError("GITHUB_TOKEN_MISSING")

    path = "state/manifests/" + quote(content_id, safe="") + ".json"
    url = f"{_API_ROOT}/repos/{_REPOSITORY}/contents/{path}?ref={_BRANCH}"
    request = Request(url, headers={
        "Accept": "application/vnd.github+json",
        "Authorization": "Bearer " + credential,
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "KVP-CEO-Decision-Mirror",
    })
    try:
        with opener(request, timeout=10) as response:
            status = getattr(response, "status", 200)
            if status != 200:
                raise RuntimeError("GITHUB_MANIFEST_UNAVAILABLE")
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        if exc.code == 404:
            raise LookupError("GITHUB_MANIFEST_NOT_FOUND") from exc
        raise RuntimeError("GITHUB_MANIFEST_UNAVAILABLE") from exc
    except (URLError, TimeoutError, OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RuntimeError("GITHUB_MANIFEST_UNAVAILABLE") from exc

    expected_path = path
    if (
        not isinstance(payload, dict)
        or payload.get("type") != "file"
        or payload.get("path") != expected_path
        or payload.get("encoding") != "base64"
        or not isinstance(payload.get("sha"), str)
        or not re.fullmatch(r"[0-9a-f]{40}", payload["sha"])
        or not isinstance(payload.get("content"), str)
    ):
        raise RuntimeError("GITHUB_MANIFEST_RESPONSE_INVALID")
    try:
        raw = base64.b64decode("".join(payload["content"].split()), validate=True)
        manifest = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RuntimeError("GITHUB_MANIFEST_CONTENT_INVALID") from exc
    if not isinstance(manifest, dict) or manifest.get("id") != content_id:
        raise RuntimeError("GITHUB_MANIFEST_ID_MISMATCH")
    return {
        "manifest": manifest,
        "blob_sha": payload["sha"],
        "repository": _REPOSITORY,
        "branch": _BRANCH,
        "path": expected_path,
    }
