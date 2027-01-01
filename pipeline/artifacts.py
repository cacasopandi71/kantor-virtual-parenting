"""Branch-scoped durable artifact storage for the queue pipeline.

The adapter speaks the S3 API used by Neon Object Storage. It is inert at
import time; tests inject an in-memory client and no bucket is provisioned here.
"""
from __future__ import annotations

import hashlib
import os
import re
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


class ArtifactStoreError(RuntimeError):
    pass


class ArtifactConflictError(ArtifactStoreError):
    pass


@dataclass(frozen=True)
class ArtifactRef:
    uri: str
    bucket: str
    key: str
    sha256: str
    md5: str
    size: int
    content_type: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _segment(value: str, name: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", value):
        raise ValueError(f"{name} tidak valid")
    return value


def _hash_file(path: Path) -> tuple[str, str, int]:
    sha = hashlib.sha256()
    md5 = hashlib.md5(usedforsecurity=False)
    size = 0
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            sha.update(chunk)
            md5.update(chunk)
            size += len(chunk)
    return sha.hexdigest(), md5.hexdigest(), size


def _not_found(exc: Exception) -> bool:
    response = getattr(exc, "response", None)
    if not isinstance(response, dict):
        return False
    error = response.get("Error") or {}
    metadata = response.get("ResponseMetadata") or {}
    return (
        str(error.get("Code", "")) in {"404", "NoSuchKey", "NotFound"}
        or metadata.get("HTTPStatusCode") == 404
    )


class NeonArtifactStore:
    """S3-compatible store; credentials are supplied by the selected Neon branch."""

    def __init__(self, bucket: str, client: Any):
        if not isinstance(bucket, str) or not bucket.strip():
            raise ValueError("bucket wajib diisi")
        self.bucket = bucket.strip()
        self.client = client

    @classmethod
    def from_env(cls, bucket: str | None = None) -> "NeonArtifactStore":
        bucket_name = (bucket or os.getenv("NEON_ARTIFACTS_BUCKET", "")).strip()
        endpoint = os.getenv("AWS_ENDPOINT_URL_S3", "").strip()
        region = os.getenv("AWS_REGION", "").strip()
        access_key = os.getenv("AWS_ACCESS_KEY_ID", "").strip()
        secret_key = os.getenv("AWS_SECRET_ACCESS_KEY", "")
        if not all((bucket_name, endpoint, region, access_key, secret_key)):
            raise ArtifactStoreError(
                "Konfigurasi Neon Object Storage belum lengkap "
                "(NEON_ARTIFACTS_BUCKET dan AWS_* wajib tersedia)"
            )
        try:
            import boto3
            from botocore.config import Config
        except ImportError as exc:
            raise ArtifactStoreError("boto3 belum terpasang") from exc
        client = boto3.client(
            "s3",
            endpoint_url=endpoint,
            region_name=region,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            config=Config(s3={"addressing_style": "path"}),
        )
        return cls(bucket_name, client)

    def _key(self, batch_id: str, job_id: str, artifact_type: str, sha256: str) -> str:
        batch = _segment(batch_id, "batch_id")
        job = _segment(job_id, "job_id")
        kind = _segment(artifact_type, "artifact_type")
        return f"jobs/{batch}/{job}/{kind}/{sha256}"

    def _head(self, key: str) -> dict[str, Any] | None:
        try:
            return self.client.head_object(Bucket=self.bucket, Key=key)
        except Exception as exc:
            if _not_found(exc):
                return None
            raise ArtifactStoreError("Gagal memeriksa metadata artefak") from exc

    def put_file(self, path: str | Path, *, batch_id: str, job_id: str,
                 artifact_type: str, content_type: str) -> ArtifactRef:
        source = Path(path)
        if not source.is_file() or source.stat().st_size <= 0:
            raise ArtifactStoreError("Artefak lokal tidak ditemukan atau kosong")
        if not isinstance(content_type, str) or "/" not in content_type:
            raise ValueError("content_type tidak valid")
        sha, md5, size = _hash_file(source)
        key = self._key(batch_id, job_id, artifact_type, sha)
        expected_metadata = {
            "sha256": sha,
            "md5": md5,
            "batch_id": batch_id,
            "job_id": job_id,
            "artifact_type": artifact_type,
        }
        existing = self._head(key)
        if existing is not None:
            metadata = {str(k).lower(): str(v) for k, v in (existing.get("Metadata") or {}).items()}
            if (int(existing.get("ContentLength", -1)) != size
                    or existing.get("ContentType") != content_type
                    or any(metadata.get(k) != v for k, v in expected_metadata.items())):
                raise ArtifactConflictError("Artefak dengan key yang sama memiliki metadata berbeda")
            return ArtifactRef(
                uri=f"s3://{self.bucket}/{key}", bucket=self.bucket, key=key,
                sha256=sha, md5=md5, size=size, content_type=content_type,
            )

        try:
            with source.open("rb") as body:
                self.client.put_object(
                    Bucket=self.bucket,
                    Key=key,
                    Body=body,
                    ContentLength=size,
                    ContentType=content_type,
                    Metadata=expected_metadata,
                )
        except Exception as exc:
            raise ArtifactStoreError("Gagal menyimpan artefak ke Neon Object Storage") from exc

        verified = self._head(key)
        if verified is None:
            raise ArtifactStoreError("Artefak tidak ditemukan setelah upload")
        metadata = {str(k).lower(): str(v) for k, v in (verified.get("Metadata") or {}).items()}
        if (int(verified.get("ContentLength", -1)) != size
                or verified.get("ContentType") != content_type
                or any(metadata.get(k) != v for k, v in expected_metadata.items())):
            raise ArtifactConflictError("Verifikasi artefak setelah upload gagal")
        return ArtifactRef(
            uri=f"s3://{self.bucket}/{key}", bucket=self.bucket, key=key,
            sha256=sha, md5=md5, size=size, content_type=content_type,
        )

    def get_file(self, ref: ArtifactRef | dict[str, Any], destination: str | Path) -> Path:
        if isinstance(ref, dict):
            try:
                ref = ArtifactRef(**ref)
            except (TypeError, ValueError) as exc:
                raise ArtifactStoreError("Referensi artefak tidak valid") from exc
        if not isinstance(ref, ArtifactRef) or ref.bucket != self.bucket:
            raise ArtifactStoreError("Referensi artefak bukan milik bucket branch ini")
        if ref.uri != f"s3://{ref.bucket}/{ref.key}" or not ref.key.startswith("jobs/"):
            raise ArtifactStoreError("URI artefak tidak valid")
        head = self._head(ref.key)
        if head is None:
            raise ArtifactStoreError("Artefak tidak ditemukan di object storage")
        metadata = {str(k).lower(): str(v) for k, v in (head.get("Metadata") or {}).items()}
        if (int(head.get("ContentLength", -1)) != ref.size
                or head.get("ContentType") != ref.content_type
                or metadata.get("sha256") != ref.sha256
                or metadata.get("md5") != ref.md5):
            raise ArtifactConflictError("Metadata artefak tidak cocok dengan referensi tersimpan")

        target = Path(destination)
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=target.parent)
        os.close(fd)
        temporary = Path(temporary_name)
        try:
            response = self.client.get_object(Bucket=self.bucket, Key=ref.key)
            body = response["Body"]
            try:
                with temporary.open("wb") as output:
                    while True:
                        chunk = body.read(1024 * 1024)
                        if not chunk:
                            break
                        output.write(chunk)
                    output.flush()
                    os.fsync(output.fileno())
            finally:
                close = getattr(body, "close", None)
                if callable(close):
                    close()
            sha, md5, size = _hash_file(temporary)
            if (sha, md5, size) != (ref.sha256, ref.md5, ref.size):
                raise ArtifactConflictError("Checksum/ukuran artefak hasil unduhan tidak cocok")
            os.replace(temporary, target)
            return target
        except ArtifactStoreError:
            raise
        except Exception as exc:
            raise ArtifactStoreError("Gagal mengunduh artefak dari Neon Object Storage") from exc
        finally:
            temporary.unlink(missing_ok=True)
