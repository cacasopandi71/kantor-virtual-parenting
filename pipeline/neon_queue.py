"""Neon PostgreSQL QueueRepository v1 adapter.

Importing this module does not connect to PostgreSQL. The adapter is opt-in and
uses one transaction/connection per operation.
"""
from __future__ import annotations

import json
import os
from datetime import datetime
from contextlib import contextmanager
from typing import Any, Callable, Iterator

from pipeline.queue import MAX_BATCH_JOBS, QueueError, create_batch

_STATES = {"queued", "processing", "retry_pending", "qc_passed", "waiting_ceo", "approved", "rejected", "failed"}
_DONE = {"qc_passed", "waiting_ceo", "approved", "rejected"}


def _positive(value: Any, name: str) -> int:
    if type(value) is not int or value <= 0:
        raise QueueError(f"{name} harus bilangan bulat positif", code="INVALID_ARGUMENT")
    return value


def _json_object(value: Any, name: str) -> str:
    if not isinstance(value, dict):
        raise QueueError(f"{name} harus berupa objek JSON", code="INVALID_ARGUMENT")
    try:
        return json.dumps(value, ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise QueueError(f"{name} bukan objek JSON valid", code="INVALID_ARGUMENT") from exc


def _dict(cursor: Any, row: Any) -> dict[str, Any] | None:
    if row is None:
        return None
    if isinstance(row, dict):
        return row
    return {(col.name if hasattr(col, "name") else col[0]): value for col, value in zip(cursor.description, row)}


def _timestamp(value: Any) -> Any:
    """Serialize database timestamps consistently as ISO-8601 strings."""
    return value.isoformat() if isinstance(value, datetime) else value


def _job(row: dict[str, Any]) -> dict[str, Any]:
    result = {key: _timestamp(value) for key, value in row.items()}
    for key in ("batch_id", "ordinal", "worker_id", "fencing_token",
                "heartbeat_at", "lease_expires_at", "version", "db_now"):
        result.pop(key, None)
    return result


def _completion_attempt_matches(job: dict[str, Any], attempt: dict[str, Any] | None,
                                worker_id: str, fencing_token: int) -> bool:
    """Only the current successful attempt may make complete() an idempotent no-op."""
    return bool(
        attempt is not None
        and attempt.get("outcome") == "succeeded"
        and attempt.get("attempt_no") == job.get("attempts")
        and attempt.get("fencing_token") == job.get("fencing_token")
        and attempt.get("worker_id") == worker_id
        and job.get("fencing_token") == fencing_token
    )


def _map_database_error(exc: Exception) -> QueueError:
    """Map PostgreSQL SQLSTATEs to stable repository error codes."""
    sqlstate = getattr(exc, "sqlstate", None) or getattr(exc, "pgcode", None)
    diag = getattr(exc, "diag", None)
    constraint = getattr(diag, "constraint_name", None)
    if sqlstate == "23505":
        if constraint == "uq_production_attempts_one_open_per_job":
            code = "ATTEMPT_INTEGRITY"
        elif constraint in {
            "production_ceo_decisions_pkey",
            "uq_production_ceo_decisions_job",
            "uq_production_ceo_source_decision",
            "uq_production_ceo_idempotency_key",
            "uq_production_audit_decision_id",
        }:
            code = "IDEMPOTENCY_CONFLICT"
        else:
            code = "DUPLICATE_ID"
    elif sqlstate == "23503":
        code = "REFERENCE_NOT_FOUND"
    elif sqlstate == "23514":
        code = ("ATTEMPT_INTEGRITY"
                if constraint and ("attempt" in constraint or "active_job" in constraint)
                else "CONSTRAINT_VIOLATION")
    elif sqlstate == "55000":
        code = "IMMUTABLE_RECORD"
    elif sqlstate in {"40P01", "40001"}:
        code = "TRANSACTION_RETRYABLE"
    elif sqlstate == "55P03":
        code = "LOCK_UNAVAILABLE"
    else:
        code = "DATABASE_ERROR"
    return QueueError("Operasi PostgreSQL gagal", code=code)


def _close_exactly_one_attempt(cur: Any, sql: str, params: tuple[Any, ...],
                               operation: str) -> None:
    """Close one open attempt or abort the enclosing transaction.

    SQL must end with RETURNING attempt_id. Fetching the returned rows (rather
    than trusting an UPDATE without RETURNING) makes the one-row invariant
    explicit and testable. QueueError is raised inside _connection's transaction
    context, so psycopg rolls back the preceding job update as well.
    """
    cur.execute(sql, params)
    rows = cur.fetchall()
    if len(rows) != 1:
        raise QueueError(
            f"{operation}: diharapkan tepat satu attempt terbuka ditutup, "
            f"tetapi {len(rows)} baris berubah",
            code="ATTEMPT_INTEGRITY",
        )


class QueueRepository:
    """PostgreSQL adapter. Inject connection_factory for offline tests."""

    def __init__(self, dsn: str | None = None,
                 connection_factory: Callable[[], Any] | None = None):
        self._dsn = dsn if dsn is not None else os.getenv("NEON_DATABASE_URL")
        self._factory = connection_factory
        if self._factory is None and not self._dsn:
            raise QueueError("NEON_DATABASE_URL belum dikonfigurasi", code="CONFIG_MISSING")

    def _connect(self) -> Any:
        if self._factory is not None:
            try:
                return self._factory()
            except Exception as exc:
                raise QueueError("Koneksi PostgreSQL gagal", code="DATABASE_UNAVAILABLE") from exc
        try:
            import psycopg
        except ImportError as exc:
            raise QueueError("Driver psycopg v3 belum terpasang", code="DRIVER_MISSING") from exc
        try:
            return psycopg.connect(self._dsn, connect_timeout=10)
        except Exception as exc:
            raise QueueError("Koneksi PostgreSQL gagal", code="DATABASE_UNAVAILABLE") from exc

    @contextmanager
    def _connection(self) -> Iterator[Any]:
        conn = self._connect()
        try:
            with conn:
                yield conn
        except QueueError:
            raise
        except Exception as exc:
            raise _map_database_error(exc) from exc
        finally:
            try:
                conn.close()
            except Exception:
                pass

    @staticmethod
    def _audit(cur: Any, batch_id: str, job_id: str, event: str,
               before: str | None, after: str | None, actor_type: str = "system",
               actor_id: str | None = None, decision_id: str | None = None,
               reason: str | None = None, payload: dict[str, Any] | None = None) -> None:
        cur.execute(
            """INSERT INTO production_audit_events
               (batch_id,job_id,event_type,from_status,to_status,actor_type,actor_id,
                decision_id,reason,payload)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb)""",
            (batch_id, job_id, event, before, after, actor_type, actor_id,
             decision_id, reason, json.dumps(payload or {}, ensure_ascii=False)),
        )

    @staticmethod
    def _get_job(cur: Any, batch_id: str, job_id: str, lock: bool = False) -> dict[str, Any]:
        cur.execute(
            "SELECT *,clock_timestamp() AS db_now FROM production_jobs "
            "WHERE batch_id=%s AND job_id=%s" + (" FOR UPDATE" if lock else ""),
            (batch_id, job_id),
        )
        row = _dict(cur, cur.fetchone())
        if row is None:
            raise QueueError("Job tidak ditemukan", code="JOB_NOT_FOUND")
        return row

    @staticmethod
    def _fence(job: dict[str, Any], worker_id: str, token: int) -> None:
        if (job["status"] != "processing" or job.get("worker_id") != worker_id
                or job.get("fencing_token") != token):
            raise QueueError("Worker atau fencing token sudah tidak berlaku", code="STALE_WORKER")
        # db_now is obtained from PostgreSQL; do not trust the worker host clock.
        if job.get("lease_expires_at") is None or job["lease_expires_at"] <= job["db_now"]:
            raise QueueError("Lease worker telah kedaluwarsa", code="LEASE_EXPIRED")

    def create_batch(self, jobs: list[dict[str, Any]], *, batch_id: str | None = None,
                     max_jobs: int = MAX_BATCH_JOBS) -> dict[str, Any]:
        batch = create_batch(jobs, batch_id=batch_id, max_jobs=max_jobs)
        with self._connection() as conn, conn.cursor() as cur:
            cur.execute(
                """INSERT INTO production_batches
                   (batch_id,schema_version,revision,max_jobs,created_at,updated_at)
                   VALUES (%s,1,0,%s,%s::timestamptz,%s::timestamptz)""",
                (batch["batch_id"], batch["max_jobs"], batch["created_at"], batch["updated_at"]),
            )
            for ordinal, item in enumerate(batch["jobs"]):
                cur.execute(
                    """INSERT INTO production_jobs
                       (batch_id,job_id,ordinal,topic,pillar,age,status,attempts,max_retries,created_at,updated_at)
                       VALUES (%s,%s,%s,%s,%s,%s,'queued',0,2,%s::timestamptz,%s::timestamptz)""",
                    (batch["batch_id"], item["job_id"], ordinal, item["topic"], item["pillar"],
                     item["age"], item["created_at"], item["updated_at"]),
                )
                self._audit(cur, batch["batch_id"], item["job_id"], "job_queued",
                            None, "queued", payload={"ordinal": ordinal})
        return self.get_batch(batch["batch_id"])

    def get_batch(self, batch_id: str) -> dict[str, Any]:
        with self._connection() as conn, conn.cursor() as cur:
            cur.execute("SELECT * FROM production_batches WHERE batch_id=%s", (batch_id,))
            batch = _dict(cur, cur.fetchone())
            if batch is None:
                raise QueueError("Batch tidak ditemukan", code="BATCH_NOT_FOUND")
            cur.execute("SELECT * FROM production_jobs WHERE batch_id=%s ORDER BY ordinal", (batch_id,))
            jobs = [_dict(cur, row) for row in cur.fetchall()]
        return {"schema_version": batch["schema_version"], "revision": batch["revision"],
                "batch_id": batch["batch_id"], "created_at": _timestamp(batch["created_at"]),
                "updated_at": _timestamp(batch["updated_at"]), "max_jobs": batch["max_jobs"],
                "jobs": [_job(item) for item in jobs]}

    def get_job(self, batch_id: str, job_id: str) -> dict[str, Any]:
        with self._connection() as conn, conn.cursor() as cur:
            return _job(self._get_job(cur, batch_id, job_id))

    def list_jobs(self, batch_id: str, *, statuses: list[str] | None = None,
                  limit: int | None = None) -> list[dict[str, Any]]:
        if statuses is not None and (not isinstance(statuses, list) or any(s not in _STATES for s in statuses)):
            raise QueueError("Filter status tidak valid", code="INVALID_ARGUMENT")
        if limit is not None and (type(limit) is not int or limit < 1):
            raise QueueError("limit harus bilangan bulat positif", code="INVALID_ARGUMENT")
        if statuses == []:
            return []
        sql, params = "SELECT * FROM production_jobs WHERE batch_id=%s", [batch_id]
        if statuses is not None:
            sql += " AND status = ANY(%s)"
            params.append(statuses)
        sql += " ORDER BY ordinal"
        if limit is not None:
            sql += " LIMIT %s"
            params.append(limit)
        with self._connection() as conn, conn.cursor() as cur:
            cur.execute(sql, tuple(params))
            return [_job(_dict(cur, row)) for row in cur.fetchall()]

    def claim_next(self, batch_id: str, *, worker_id: str,
                   lease_seconds: int) -> dict[str, Any] | None:
        if not isinstance(worker_id, str) or not worker_id.strip():
            raise QueueError("worker_id tidak boleh kosong", code="INVALID_ARGUMENT")
        _positive(lease_seconds, "lease_seconds")
        with self._connection() as conn, conn.cursor() as cur:
            # Batch-first lock serializes claimers and preserves one active job/batch.
            cur.execute("SELECT batch_id FROM production_batches WHERE batch_id=%s FOR UPDATE", (batch_id,))
            if cur.fetchone() is None:
                raise QueueError("Batch tidak ditemukan", code="BATCH_NOT_FOUND")
            cur.execute("SELECT 1 FROM production_jobs WHERE batch_id=%s AND status='processing'", (batch_id,))
            if cur.fetchone() is not None:
                return None
            cur.execute(
                """SELECT * FROM production_jobs
                   WHERE batch_id=%s AND status IN ('queued','retry_pending')
                   ORDER BY ordinal FOR UPDATE SKIP LOCKED LIMIT 1""", (batch_id,),
            )
            candidate = _dict(cur, cur.fetchone())
            if candidate is None:
                return None
            cur.execute(
                """UPDATE production_jobs SET status='processing',attempts=attempts+1,
                     worker_id=%s,fencing_token=fencing_token+1,
                     started_at=COALESCE(started_at,clock_timestamp()),
                     attempt_started_at=clock_timestamp(),heartbeat_at=clock_timestamp(),
                     lease_expires_at=clock_timestamp()+(%s * interval '1 second'),
                     last_error=NULL,finished_at=NULL,version=version+1,updated_at=clock_timestamp()
                   WHERE batch_id=%s AND job_id=%s RETURNING *""",
                (worker_id.strip(), lease_seconds, batch_id, candidate["job_id"]),
            )
            claimed = _dict(cur, cur.fetchone())
            cur.execute(
                """INSERT INTO production_attempts
                   (batch_id,job_id,attempt_no,worker_id,fencing_token,started_at)
                   VALUES (%s,%s,%s,%s,%s,clock_timestamp())""",
                (batch_id, claimed["job_id"], claimed["attempts"], worker_id.strip(), claimed["fencing_token"]),
            )
            self._audit(cur, batch_id, claimed["job_id"], "job_claimed", candidate["status"],
                        "processing", "worker", worker_id.strip(),
                        payload={"fencing_token": claimed["fencing_token"], "attempt": claimed["attempts"]})
        return {**_job(claimed), "worker_id": claimed["worker_id"],
                "fencing_token": claimed["fencing_token"],
                "heartbeat_at": _timestamp(claimed["heartbeat_at"]),
                "lease_expires_at": _timestamp(claimed["lease_expires_at"])}

    def heartbeat(self, batch_id: str, job_id: str, *, worker_id: str,
                  fencing_token: int, lease_seconds: int) -> dict[str, Any]:
        _positive(fencing_token, "fencing_token")
        _positive(lease_seconds, "lease_seconds")
        with self._connection() as conn, conn.cursor() as cur:
            cur.execute(
                """UPDATE production_jobs SET heartbeat_at=clock_timestamp(),
                     lease_expires_at=clock_timestamp()+(%s * interval '1 second'),
                     version=version+1,updated_at=clock_timestamp()
                   WHERE batch_id=%s AND job_id=%s AND status='processing'
                     AND worker_id=%s AND fencing_token=%s
                     AND lease_expires_at > clock_timestamp() RETURNING *""",
                (lease_seconds, batch_id, job_id, worker_id, fencing_token),
            )
            row = _dict(cur, cur.fetchone())
            if row is None:
                current = self._get_job(cur, batch_id, job_id)
                self._fence(current, worker_id, fencing_token)
                raise QueueError("Lease worker tidak dapat diperpanjang", code="LEASE_CONFLICT")
        return {**_job(row), "worker_id": row["worker_id"], "fencing_token": row["fencing_token"],
                "heartbeat_at": _timestamp(row["heartbeat_at"]),
                "lease_expires_at": _timestamp(row["lease_expires_at"])}

    def complete(self, batch_id: str, job_id: str, result: dict[str, Any], *,
                 worker_id: str, fencing_token: int) -> dict[str, Any]:
        encoded = _json_object(result, "result")
        _positive(fencing_token, "fencing_token")
        with self._connection() as conn, conn.cursor() as cur:
            job = self._get_job(cur, batch_id, job_id, lock=True)
            if job["status"] in _DONE:
                cur.execute(
                    """SELECT outcome,attempt_no,fencing_token,worker_id
                       FROM production_attempts WHERE batch_id=%s AND job_id=%s
                         AND worker_id=%s AND fencing_token=%s""",
                    (batch_id, job_id, worker_id, fencing_token),
                )
                attempt = _dict(cur, cur.fetchone())
                if (not _completion_attempt_matches(job, attempt, worker_id, fencing_token)
                        or job.get("result") != result):
                    raise QueueError("Worker/token lama atau result berbeda", code="STALE_WORKER")
                self._persist_qc_artifact_outbox(cur, batch_id, job_id, result)
                return _job(job)
            self._fence(job, worker_id, fencing_token)
            cur.execute(
                """UPDATE production_jobs SET status='qc_passed',result=%s::jsonb,
                     finished_at=clock_timestamp(),worker_id=NULL,lease_expires_at=NULL,
                     version=version+1,updated_at=clock_timestamp()
                   WHERE batch_id=%s AND job_id=%s AND status='processing'
                     AND worker_id=%s AND fencing_token=%s
                     AND lease_expires_at > clock_timestamp() RETURNING *""",
                (encoded, batch_id, job_id, worker_id, fencing_token),
            )
            updated = _dict(cur, cur.fetchone())
            if updated is None:
                raise QueueError("Lease worker telah kedaluwarsa", code="LEASE_EXPIRED")
            _close_exactly_one_attempt(
                cur,
                """UPDATE production_attempts SET finished_at=clock_timestamp(),outcome='succeeded'
                   WHERE batch_id=%s AND job_id=%s AND worker_id=%s AND fencing_token=%s
                     AND finished_at IS NULL
                   RETURNING attempt_id""",
                (batch_id, job_id, worker_id, fencing_token),
                "complete",
            )
            self._persist_qc_artifact_outbox(cur, batch_id, job_id, result)
            self._audit(cur, batch_id, job_id, "job_completed", "processing", "qc_passed",
                        "worker", worker_id, payload={"fencing_token": fencing_token})
        return _job(updated)

    @staticmethod
    def _persist_qc_artifact_outbox(cur: Any, batch_id: str, job_id: str,
                                    result: dict[str, Any]) -> None:
        """Atomically register a durable QC artifact and Drive handoff event."""
        ref = result.get("artifact_ref")
        if ref is None:
            return
        required = {"uri", "bucket", "key", "sha256", "md5", "size", "content_type"}
        if not isinstance(ref, dict) or not required.issubset(ref):
            raise QueueError("artifact_ref tidak lengkap", code="INVALID_ARGUMENT")
        if (not all(isinstance(ref[k], str) and ref[k].strip()
                    for k in ("uri", "bucket", "key", "sha256", "md5", "content_type"))
                or type(ref["size"]) is not int or ref["size"] <= 0
                or len(ref["sha256"]) != 64 or any(x not in "0123456789abcdef" for x in ref["sha256"])
                or len(ref["md5"]) != 32 or any(x not in "0123456789abcdef" for x in ref["md5"])
                or ref["uri"] != "s3://" + ref["bucket"] + "/" + ref["key"]
                or not ref["key"].startswith("jobs/" + batch_id + "/" + job_id + "/")):
            raise QueueError("artifact_ref tidak valid atau tidak cocok dengan job", code="INVALID_ARGUMENT")
        artifact_type = result.get("artifact_type")
        if not isinstance(artifact_type, str) or not artifact_type.strip():
            raise QueueError("artifact_type wajib untuk artifact_ref", code="INVALID_ARGUMENT")
        metadata = {k: ref[k] for k in ("bucket", "key", "md5", "size", "content_type")}
        cur.execute(
            """INSERT INTO production_artifacts
               (batch_id,job_id,artifact_type,uri,checksum_sha256,metadata)
               VALUES (%s,%s,%s,%s,%s,%s::jsonb)
               ON CONFLICT (batch_id,job_id,artifact_type,uri) DO NOTHING""",
            (batch_id, job_id, artifact_type, ref["uri"], ref["sha256"],
             json.dumps(metadata, ensure_ascii=False)),
        )
        cur.execute(
            """SELECT checksum_sha256,metadata FROM production_artifacts
               WHERE batch_id=%s AND job_id=%s AND artifact_type=%s AND uri=%s""",
            (batch_id, job_id, artifact_type, ref["uri"]),
        )
        artifact = _dict(cur, cur.fetchone())
        if artifact is None or artifact["checksum_sha256"] != ref["sha256"] or artifact["metadata"] != metadata:
            raise QueueError("Identitas artefak bertentangan dengan catatan tersimpan",
                             code="IDEMPOTENCY_CONFLICT")
        manifest = result.get("manifest")
        if not isinstance(manifest, dict) or manifest.get("id") != job_id:
            raise QueueError("manifest wajib berupa objek dengan id job yang sama",
                             code="INVALID_ARGUMENT")
        _json_object(manifest, "manifest")
        event_key = "drive_review_handoff:" + batch_id + ":" + job_id
        payload = {"artifact_ref": ref, "artifact_type": artifact_type,
                   "manifest": manifest, "qc_passed": True}
        cur.execute(
            """INSERT INTO production_outbox(event_key,batch_id,job_id,event_type,payload)
               VALUES (%s,%s,%s,'drive_review_handoff',%s::jsonb)
               ON CONFLICT (event_key) DO NOTHING""",
            (event_key, batch_id, job_id, json.dumps(payload, ensure_ascii=False)),
        )
        cur.execute("SELECT batch_id,job_id,event_type,payload FROM production_outbox WHERE event_key=%s",
                    (event_key,))
        event = _dict(cur, cur.fetchone())
        if (event is None or event["batch_id"] != batch_id or event["job_id"] != job_id
                or event["event_type"] != "drive_review_handoff"
                or any(event["payload"].get(key) != value for key, value in payload.items())):
            raise QueueError("Event outbox bertentangan dengan event yang sudah ada",
                             code="IDEMPOTENCY_CONFLICT")

    def fail(self, batch_id: str, job_id: str, error: str, *,
             worker_id: str, fencing_token: int) -> dict[str, Any]:
        _positive(fencing_token, "fencing_token")
        message = str(error or "kesalahan tidak diketahui")[:1000]
        with self._connection() as conn, conn.cursor() as cur:
            job = self._get_job(cur, batch_id, job_id, lock=True)
            self._fence(job, worker_id, fencing_token)
            target = "retry_pending" if job["attempts"] <= job["max_retries"] else "failed"
            cur.execute(
                """UPDATE production_jobs SET status=%s,last_error=%s,
                     finished_at=CASE WHEN %s='failed' THEN clock_timestamp() ELSE NULL END,
                     worker_id=NULL,lease_expires_at=NULL,version=version+1,updated_at=clock_timestamp()
                   WHERE batch_id=%s AND job_id=%s AND status='processing'
                     AND worker_id=%s AND fencing_token=%s
                     AND lease_expires_at > clock_timestamp() RETURNING *""",
                (target, message, target, batch_id, job_id, worker_id, fencing_token),
            )
            updated = _dict(cur, cur.fetchone())
            if updated is None:
                raise QueueError("Lease worker telah kedaluwarsa", code="LEASE_EXPIRED")
            _close_exactly_one_attempt(
                cur,
                """UPDATE production_attempts SET finished_at=clock_timestamp(),outcome=%s,error=%s
                   WHERE batch_id=%s AND job_id=%s AND worker_id=%s AND fencing_token=%s
                     AND finished_at IS NULL
                   RETURNING attempt_id""",
                (target, message, batch_id, job_id, worker_id, fencing_token),
                "fail",
            )
            self._audit(cur, batch_id, job_id, "job_failed", "processing", target,
                        "worker", worker_id, reason=message, payload={"fencing_token": fencing_token})
        return _job(updated)

    def submit_for_ceo(self, batch_id: str, job_id: str) -> dict[str, Any]:
        with self._connection() as conn, conn.cursor() as cur:
            job = self._get_job(cur, batch_id, job_id, lock=True)
            if job["status"] == "waiting_ceo":
                return _job(job)
            if job["status"] != "qc_passed":
                raise QueueError("Hanya qc_passed dapat diajukan ke CEO", code="INVALID_TRANSITION")
            cur.execute(
                """UPDATE production_jobs SET status='waiting_ceo',version=version+1,
                     updated_at=clock_timestamp() WHERE batch_id=%s AND job_id=%s RETURNING *""",
                (batch_id, job_id),
            )
            updated = _dict(cur, cur.fetchone())
            self._audit(cur, batch_id, job_id, "submitted_for_ceo", "qc_passed", "waiting_ceo")
        return _job(updated)

    def decide_ceo(self, batch_id: str, job_id: str, *, approved: bool,
                   actor_id: str, decision_id: str, reason: str | None = None) -> dict[str, Any]:
        """Reject unverified direct decisions.

        CEO approval authority is the HMAC-signed GitHub manifest. This legacy
        raw-argument method cannot prove that source and must remain fail-closed
        until mirror_ceo_decision_from_github() is called through the trusted backend entrypoint.
        """
        raise QueueError(
            "Keputusan CEO wajib berasal dari receipt GitHub manifest HMAC terverifikasi",
            code="SOURCE_RECEIPT_REQUIRED",
        )

    def mirror_ceo_decision_from_github(
        self, batch_id: str, job_id: str, *,
        signing_secret: str | None = None,
        expected_ceo_email: str | None = None,
        github_token: str | None = None,
    ) -> dict[str, Any]:
        """Load the authoritative manifest from fixed GitHub main, then mirror it.

        This is the intended backend entry point. Repository, branch and path
        are pinned inside the loader; browser-provided URLs/manifests are not
        accepted. No GitHub write, Drive operation, or Publisher dispatch occurs.
        """
        from pipeline.github_manifest import load_authoritative_ceo_manifest

        try:
            loaded = load_authoritative_ceo_manifest(job_id, token=github_token)
        except ValueError as exc:
            raise QueueError("Content ID tidak valid", code="INVALID_ARGUMENT") from exc
        except LookupError as exc:
            raise QueueError("Manifest otoritatif tidak ditemukan di GitHub main",
                             code="SOURCE_MANIFEST_NOT_FOUND") from exc
        except RuntimeError as exc:
            code = str(exc)
            if code == "GITHUB_TOKEN_MISSING":
                raise QueueError("GITHUB_ACTIONS_TOKEN belum dikonfigurasi",
                                 code="CONFIG_MISSING") from exc
            raise QueueError("Manifest GitHub tidak dapat diverifikasi/dibaca",
                             code="SOURCE_MANIFEST_UNAVAILABLE") from exc

        manifest = loaded["manifest"]
        if manifest.get("id") != job_id:
            raise QueueError("ID manifest GitHub tidak sama dengan job",
                             code="SOURCE_PACKAGE_MISMATCH")
        return self._mirror_verified_manifest(
            batch_id, job_id, manifest,
            signing_secret=signing_secret,
            expected_ceo_email=expected_ceo_email,
        )

    def _mirror_verified_manifest(self, batch_id: str, job_id: str, manifest: dict[str, Any], *,
                            signing_secret: str | None = None,
                            expected_ceo_email: str | None = None) -> dict[str, Any]:
        """Verify the source GitHub manifest HMAC, then mirror it transactionally.

        The manifest must be loaded server-side from the authoritative GitHub
        repository/branch. A browser-provided receipt is never accepted. The
        Neon row is an immutable audit mirror only; it is not a publisher grant.
        """
        from pipeline.ceo_decision_mirror import build_verified_ceo_receipt

        secret = signing_secret if signing_secret is not None else os.getenv("CEO_APPROVAL_SIGNING_SECRET", "")
        ceo_email = (expected_ceo_email if expected_ceo_email is not None
                     else os.getenv("CEO_APPROVAL_CEO_EMAIL", ""))
        receipt = build_verified_ceo_receipt(
            manifest, signing_secret=secret, expected_ceo_email=ceo_email,
        )
        if receipt["content_id"] != job_id:
            raise QueueError("Content ID manifest tidak sama dengan job", code="SOURCE_PACKAGE_MISMATCH")

        decision_id = receipt["source_decision_id"]
        with self._connection() as conn, conn.cursor() as cur:
            job = self._get_job(cur, batch_id, job_id, lock=True)
            # Bind the CEO's signed package hash to the exact QC-passed video
            # artifact currently committed on this job, not merely to a hash
            # repeated inside the GitHub manifest.
            result = job.get("result")
            artifact_ref = result.get("artifact_ref") if isinstance(result, dict) else None
            if (
                not isinstance(result, dict)
                or result.get("qc_passed") is not True
                or result.get("artifact_type") != "video"
                or not isinstance(artifact_ref, dict)
                or artifact_ref.get("sha256") != receipt["package_sha256"]
            ):
                raise QueueError(
                    "Artefak video QC yang disetujui tidak cocok dengan hasil job tersimpan",
                    code="SOURCE_PACKAGE_MISMATCH",
                )
            cur.execute(
                """SELECT checksum_sha256,metadata FROM production_artifacts
                   WHERE batch_id=%s AND job_id=%s AND artifact_type='video'
                     AND checksum_sha256=%s
                   FOR UPDATE""",
                (batch_id, job_id, receipt["package_sha256"]),
            )
            stored_artifact = _dict(cur, cur.fetchone())
            if stored_artifact is None:
                cur.execute(
                    """SELECT count(*) FROM production_artifacts
                       WHERE batch_id=%s AND job_id=%s AND artifact_type='video'""",
                    (batch_id, job_id),
                )
                artifact_count = cur.fetchone()[0]
                code = "SOURCE_ARTIFACT_NOT_FOUND" if artifact_count == 0 else "SOURCE_PACKAGE_MISMATCH"
                raise QueueError(
                    "Checksum approval tidak cocok dengan artefak video QueueRepository",
                    code=code,
                )
            expected_metadata = {
                "bucket": artifact_ref.get("bucket"),
                "key": artifact_ref.get("key"),
                "md5": artifact_ref.get("md5"),
                "size": artifact_ref.get("size"),
                "content_type": artifact_ref.get("content_type"),
            }
            if (
                stored_artifact["checksum_sha256"] != artifact_ref["sha256"]
                or stored_artifact["metadata"] != expected_metadata
                or not isinstance(artifact_ref.get("content_type"), str)
                or not artifact_ref["content_type"].startswith("video/")
            ):
                raise QueueError(
                    "Checksum/metadata artefak video tersimpan tidak cocok dengan hasil job",
                    code="SOURCE_PACKAGE_MISMATCH",
                )

            cur.execute(
                """SELECT decision_id,batch_id,job_id,actor_id,approved,decided_at,
                          source_system,source_decision_id,idempotency_key,
                          source_event_sha256,source_signature_sha256,content_id,
                          authenticated_actor,source_actor,source_decided_at,
                          video_file_id,manifest_file_id,package_sha256,method
                   FROM production_ceo_decisions
                   WHERE batch_id=%s AND job_id=%s FOR UPDATE""",
                (batch_id, job_id),
            )
            existing = _dict(cur, cur.fetchone())
            if existing is not None:
                expected_values = {
                    "decision_id": decision_id, "actor_id": receipt["authenticated_actor"],
                    "approved": True, "source_system": receipt["source_system"],
                    "source_decision_id": decision_id, "idempotency_key": receipt["idempotency_key"],
                    "source_event_sha256": receipt["source_event_sha256"],
                    "source_signature_sha256": receipt["source_signature_sha256"],
                    "content_id": receipt["content_id"],
                    "authenticated_actor": receipt["authenticated_actor"],
                    "source_actor": receipt["source_actor"],
                    "source_decided_at": datetime.fromisoformat(receipt["source_decided_at"]),
                    "video_file_id": receipt["video_file_id"],
                    "manifest_file_id": receipt["manifest_file_id"],
                    "package_sha256": receipt["package_sha256"], "method": receipt["method"],
                }
                for key, value in expected_values.items():
                    if existing.get(key) != value:
                        raise QueueError("Keputusan CEO berbeda dengan receipt sumber tersimpan",
                                         code="IDEMPOTENCY_CONFLICT")
                if job["status"] != "approved":
                    raise QueueError("Mirror keputusan ada tetapi status job tidak konsisten",
                                     code="DECISION_INTEGRITY")
                return _job(job)

            if job["status"] != "waiting_ceo":
                raise QueueError("Job harus waiting_ceo sebelum mirror keputusan CEO",
                                 code="INVALID_TRANSITION")


            cur.execute(
                """INSERT INTO production_ceo_decisions
                   (decision_id,batch_id,job_id,actor_id,approved,reason,decided_at,
                    source_system,source_decision_id,idempotency_key,source_event_sha256,
                    source_signature_sha256,content_id,authenticated_actor,source_actor,
                    source_decided_at,video_file_id,manifest_file_id,package_sha256,method)
                   VALUES (%s,%s,%s,%s,TRUE,%s,%s::timestamptz,
                           %s,%s,%s,%s,%s,%s,%s,%s,%s::timestamptz,%s,%s,%s,%s)""",
                (decision_id, batch_id, job_id, receipt["authenticated_actor"],
                 "Mirrored from signed GitHub CEO manifest", receipt["source_decided_at"],
                 receipt["source_system"], receipt["source_decision_id"],
                 receipt["idempotency_key"], receipt["source_event_sha256"],
                 receipt["source_signature_sha256"], receipt["content_id"],
                 receipt["authenticated_actor"], receipt["source_actor"],
                 receipt["source_decided_at"], receipt["video_file_id"],
                 receipt["manifest_file_id"], receipt["package_sha256"], receipt["method"]),
            )
            cur.execute(
                """UPDATE production_jobs SET status='approved',version=version+1,
                     updated_at=clock_timestamp()
                   WHERE batch_id=%s AND job_id=%s AND status='waiting_ceo' RETURNING *""",
                (batch_id, job_id),
            )
            updated = _dict(cur, cur.fetchone())
            if updated is None:
                raise QueueError("Job berubah saat mirror keputusan CEO", code="INVALID_TRANSITION")
            self._audit(
                cur, batch_id, job_id, "ceo_decision_mirrored", "waiting_ceo", "approved",
                "ceo", receipt["authenticated_actor"], decision_id,
                reason="GitHub manifest HMAC terverifikasi",
                payload={
                    "source_system": receipt["source_system"],
                    "source_decision_id": decision_id,
                    "idempotency_key": receipt["idempotency_key"],
                    "source_event_sha256": receipt["source_event_sha256"],
                    "source_signature_sha256": receipt["source_signature_sha256"],
                    "content_id": receipt["content_id"],
                    "video_file_id": receipt["video_file_id"],
                    "manifest_file_id": receipt["manifest_file_id"],
                    "package_sha256": receipt["package_sha256"],
                },
            )
        return _job(updated)

    def recover_stale(self, batch_id: str | None = None, *, limit: int = 100) -> list[dict[str, Any]]:
        _positive(limit, "limit")
        recovered: list[dict[str, Any]] = []
        with self._connection() as conn, conn.cursor() as cur:
            if batch_id is not None:
                cur.execute("SELECT batch_id FROM production_batches WHERE batch_id=%s FOR UPDATE", (batch_id,))
                if cur.fetchone() is None:
                    raise QueueError("Batch tidak ditemukan", code="BATCH_NOT_FOUND")
                batches = [batch_id]
            else:
                # Lock batch rows first (same lock order as claim_next), then their jobs.
                cur.execute(
                    """SELECT b.batch_id FROM production_batches b
                       WHERE EXISTS (SELECT 1 FROM production_jobs j WHERE j.batch_id=b.batch_id
                         AND j.status='processing' AND j.lease_expires_at<=clock_timestamp())
                       ORDER BY b.batch_id LIMIT %s FOR UPDATE OF b SKIP LOCKED""",
                    (limit - len(recovered),),
                )
                batches = [row[0] for row in cur.fetchall()]
            for current_batch in batches:
                if len(recovered) >= limit:
                    break
                cur.execute(
                    """SELECT * FROM production_jobs WHERE batch_id=%s AND status='processing'
                       AND lease_expires_at<=clock_timestamp() ORDER BY ordinal
                       FOR UPDATE SKIP LOCKED LIMIT %s""",
                    (current_batch, limit - len(recovered)),
                )
                for stale in [_dict(cur, row) for row in cur.fetchall()]:
                    target = "retry_pending" if stale["attempts"] <= stale["max_retries"] else "failed"
                    cur.execute(
                        """UPDATE production_jobs SET status=%s,
                             last_error='lease kedaluwarsa; worker sebelumnya tidak menyelesaikan job',
                             finished_at=CASE WHEN %s='failed' THEN clock_timestamp() ELSE NULL END,
                             worker_id=NULL,lease_expires_at=NULL,version=version+1,updated_at=clock_timestamp()
                           WHERE batch_id=%s AND job_id=%s RETURNING *""",
                        (target, target, current_batch, stale["job_id"]),
                    )
                    updated = _dict(cur, cur.fetchone())
                    _close_exactly_one_attempt(
                        cur,
                        """UPDATE production_attempts SET finished_at=clock_timestamp(),
                             outcome='lease_expired',error='lease kedaluwarsa'
                           WHERE batch_id=%s AND job_id=%s AND fencing_token=%s AND finished_at IS NULL
                           RETURNING attempt_id""",
                        (current_batch, stale["job_id"], stale["fencing_token"]),
                        "recover_stale",
                    )
                    self._audit(cur, current_batch, stale["job_id"], "lease_recovered",
                                "processing", target,
                                payload={"fencing_token": stale["fencing_token"]})
                    recovered.append({"batch_id": current_batch, **_job(updated)})
        return recovered

    def claim_outbox_next(self, *, worker_id: str, lease_seconds: int,
                          event_types: list[str] | None = None) -> dict[str, Any] | None:
        if not isinstance(worker_id, str) or not worker_id.strip():
            raise QueueError("worker_id tidak boleh kosong", code="INVALID_ARGUMENT")
        _positive(lease_seconds, "lease_seconds")
        if event_types is not None and (not isinstance(event_types, list)
                or any(not isinstance(x, str) or not x.strip() for x in event_types)):
            raise QueueError("event_types tidak valid", code="INVALID_ARGUMENT")
        if event_types == []:
            return None
        with self._connection() as conn, conn.cursor() as cur:
            sql = """SELECT * FROM production_outbox
                     WHERE status IN ('pending','failed') AND available_at<=clock_timestamp()"""
            params: list[Any] = []
            if event_types is not None:
                sql += " AND event_type = ANY(%s)"
                params.append(event_types)
            sql += " ORDER BY available_at,outbox_id FOR UPDATE SKIP LOCKED LIMIT 1"
            cur.execute(sql, tuple(params))
            event = _dict(cur, cur.fetchone())
            if event is None:
                return None
            cur.execute(
                """UPDATE production_outbox SET status='processing',attempts=attempts+1,
                     locked_by=%s,fencing_token=fencing_token+1,
                     lease_expires_at=clock_timestamp()+(%s * interval '1 second'),
                     last_error=NULL,updated_at=clock_timestamp()
                   WHERE outbox_id=%s RETURNING *""",
                (worker_id.strip(), lease_seconds, event["outbox_id"]),
            )
            claimed = _dict(cur, cur.fetchone())
        return {**claimed, "lease_expires_at": _timestamp(claimed["lease_expires_at"]),
                "available_at": _timestamp(claimed["available_at"]),
                "created_at": _timestamp(claimed["created_at"]),
                "updated_at": _timestamp(claimed["updated_at"])}

    def heartbeat_outbox(self, outbox_id: int, *, worker_id: str,
                         fencing_token: int, lease_seconds: int) -> dict[str, Any]:
        _positive(outbox_id, "outbox_id")
        _positive(fencing_token, "fencing_token")
        _positive(lease_seconds, "lease_seconds")
        if not isinstance(worker_id, str) or not worker_id.strip():
            raise QueueError("worker_id tidak boleh kosong", code="INVALID_ARGUMENT")
        with self._connection() as conn, conn.cursor() as cur:
            cur.execute(
                """UPDATE production_outbox SET lease_expires_at=clock_timestamp()+(%s * interval '1 second'),
                     updated_at=clock_timestamp()
                   WHERE outbox_id=%s AND status='processing' AND locked_by=%s
                     AND fencing_token=%s AND lease_expires_at>clock_timestamp() RETURNING *""",
                (lease_seconds, outbox_id, worker_id.strip(), fencing_token),
            )
            row = _dict(cur, cur.fetchone())
            if row is None:
                raise QueueError("Lease outbox sudah tidak berlaku", code="STALE_WORKER")
        return {**row, "lease_expires_at": _timestamp(row["lease_expires_at"]),
                "available_at": _timestamp(row["available_at"]),
                "created_at": _timestamp(row["created_at"]),
                "updated_at": _timestamp(row["updated_at"])}

    def complete_drive_handoff(self, outbox_id: int, *, worker_id: str,
                                fencing_token: int, drive_receipt: dict[str, Any]) -> dict[str, Any]:
        _positive(outbox_id, "outbox_id")
        _positive(fencing_token, "fencing_token")
        receipt_json = _json_object(drive_receipt, "drive_receipt")
        if not isinstance(worker_id, str) or not worker_id.strip():
            raise QueueError("worker_id tidak boleh kosong", code="INVALID_ARGUMENT")
        with self._connection() as conn, conn.cursor() as cur:
            cur.execute("SELECT *,clock_timestamp() AS db_now FROM production_outbox WHERE outbox_id=%s FOR UPDATE",
                        (outbox_id,))
            event = _dict(cur, cur.fetchone())
            if event is None:
                raise QueueError("Outbox event tidak ditemukan", code="OUTBOX_NOT_FOUND")
            if event["status"] == "delivered":
                if event["event_type"] != "drive_review_handoff":
                    raise QueueError("Jenis event bukan Drive handoff", code="INVALID_TRANSITION")
                if event["payload"].get("drive_receipt") != drive_receipt:
                    raise QueueError("Receipt handoff berbeda dari receipt tersimpan",
                                     code="IDEMPOTENCY_CONFLICT")
                return event
            if (event["status"] != "processing" or event["locked_by"] != worker_id.strip()
                    or event["fencing_token"] != fencing_token
                    or event["lease_expires_at"] is None
                    or event["lease_expires_at"] <= event["db_now"]):
                raise QueueError("Lease outbox sudah tidak berlaku", code="STALE_WORKER")
            if event["event_type"] != "drive_review_handoff":
                raise QueueError("Jenis event bukan Drive handoff", code="INVALID_TRANSITION")
            job = self._get_job(cur, event["batch_id"], event["job_id"], lock=True)
            if job["status"] != "qc_passed":
                raise QueueError("Job harus qc_passed sebelum handoff", code="INVALID_TRANSITION")
            cur.execute(
                """UPDATE production_outbox SET status='delivered',delivered_at=clock_timestamp(),
                     locked_by=NULL,lease_expires_at=NULL,updated_at=clock_timestamp(),
                     payload=payload || jsonb_build_object('drive_receipt',%s::jsonb)
                   WHERE outbox_id=%s AND status='processing' AND locked_by=%s AND fencing_token=%s
                     AND lease_expires_at>clock_timestamp() RETURNING *""",
                (receipt_json, outbox_id, worker_id.strip(), fencing_token),
            )
            delivered = _dict(cur, cur.fetchone())
            if delivered is None:
                raise QueueError("Lease outbox kedaluwarsa saat commit", code="STALE_WORKER")
            cur.execute(
                """UPDATE production_jobs SET status='waiting_ceo',version=version+1,
                     updated_at=clock_timestamp()
                   WHERE batch_id=%s AND job_id=%s AND status='qc_passed' RETURNING *""",
                (event["batch_id"], event["job_id"]),
            )
            if cur.fetchone() is None:
                raise QueueError("Job berubah sebelum handoff selesai", code="INVALID_TRANSITION")
            self._audit(cur, event["batch_id"], event["job_id"], "drive_handoff_completed",
                        "qc_passed", "waiting_ceo", "worker", worker_id.strip(),
                        payload={"outbox_id": outbox_id, "fencing_token": fencing_token,
                                 "drive_receipt": drive_receipt})
        return delivered

    def fail_outbox(self, outbox_id: int, *, worker_id: str, fencing_token: int,
                    error: str, retry_after_seconds: int = 60) -> dict[str, Any]:
        _positive(outbox_id, "outbox_id")
        _positive(fencing_token, "fencing_token")
        _positive(retry_after_seconds, "retry_after_seconds")
        if retry_after_seconds > 86400:
            raise QueueError("retry_after_seconds maksimum 86400", code="INVALID_ARGUMENT")
        if not isinstance(worker_id, str) or not worker_id.strip():
            raise QueueError("worker_id tidak boleh kosong", code="INVALID_ARGUMENT")
        message = str(error or "kesalahan tidak diketahui")[:1000]
        with self._connection() as conn, conn.cursor() as cur:
            cur.execute(
                """UPDATE production_outbox SET status='failed',last_error=%s,
                     available_at=clock_timestamp()+(%s * interval '1 second'),
                     locked_by=NULL,lease_expires_at=NULL,updated_at=clock_timestamp()
                   WHERE outbox_id=%s AND status='processing' AND locked_by=%s
                     AND fencing_token=%s AND lease_expires_at>clock_timestamp() RETURNING *""",
                (message, retry_after_seconds, outbox_id, worker_id.strip(), fencing_token),
            )
            row = _dict(cur, cur.fetchone())
            if row is None:
                raise QueueError("Lease outbox sudah tidak berlaku", code="STALE_WORKER")
        return row

    def recover_stale_outbox(self, *, limit: int = 100,
                             retry_after_seconds: int = 60) -> list[dict[str, Any]]:
        _positive(limit, "limit")
        _positive(retry_after_seconds, "retry_after_seconds")
        if retry_after_seconds > 86400:
            raise QueueError("retry_after_seconds maksimum 86400", code="INVALID_ARGUMENT")
        with self._connection() as conn, conn.cursor() as cur:
            cur.execute(
                """WITH stale AS (
                     SELECT outbox_id FROM production_outbox
                     WHERE status='processing' AND lease_expires_at<=clock_timestamp()
                     ORDER BY lease_expires_at,outbox_id
                     FOR UPDATE SKIP LOCKED LIMIT %s
                   )
                   UPDATE production_outbox o SET status='failed',
                     last_error='lease outbox kedaluwarsa',
                     available_at=clock_timestamp()+(%s * interval '1 second'),
                     locked_by=NULL,lease_expires_at=NULL,updated_at=clock_timestamp()
                   FROM stale WHERE o.outbox_id=stale.outbox_id RETURNING o.*""",
                (limit, retry_after_seconds),
            )
            return [_dict(cur, row) for row in cur.fetchall()]

