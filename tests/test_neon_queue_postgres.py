"""Opt-in PostgreSQL acceptance tests for QueueRepository v1.

No database is provisioned. Set QUEUE_REPOSITORY_TEST_DSN to an existing,
disposable LOCAL database named queue_repository_test or queue_repository_test_*.
The suite creates/drops only a unique schema, applies the migration there, and
refuses non-local hosts and database names without the test-only prefix.
"""
from __future__ import annotations

import os
import unittest
import uuid
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from pipeline.neon_queue import QueueRepository
from pipeline.queue import QueueError

_DSN_ENV = "QUEUE_REPOSITORY_TEST_DSN"
_DB_PREFIX = "queue_repository_test"


def _validate_local_dsn(dsn: str, conninfo_to_dict: Any) -> None:
    info = conninfo_to_dict(dsn)
    host = (info.get("host") or "").strip()
    hostaddr = (info.get("hostaddr") or "").strip()
    dbname = (info.get("dbname") or "").strip()
    service = (info.get("service") or "").strip()
    local_host = host in {"localhost", "127.0.0.1", "::1"} or host.startswith("/")
    local_hostaddr = not hostaddr or hostaddr in {"127.0.0.1", "::1"}
    if service or not local_host or not local_hostaddr:
        raise RuntimeError(f"{_DSN_ENV} hanya boleh menunjuk PostgreSQL lokal; host={host!r}")
    if not (dbname == _DB_PREFIX or dbname.startswith(_DB_PREFIX + "_")):
        raise RuntimeError(f"Nama database harus {_DB_PREFIX} atau {_DB_PREFIX}_...")


class LocalDatabaseSafetyGuardTests(unittest.TestCase):
    def test_localhost_and_test_database_prefix_are_required(self):
        parser = lambda _dsn: {"host": "127.0.0.1", "dbname": "queue_repository_test_ci"}
        _validate_local_dsn("unused", parser)

        cases = (
            {"host": "db.example.com", "dbname": "queue_repository_test_ci"},
            {"host": "127.0.0.1", "dbname": "production"},
            {"host": "", "dbname": "queue_repository_test_ci"},
            {"host": "", "hostaddr": "203.0.113.10", "dbname": "queue_repository_test_ci"},
            {"host": "", "service": "remote-service", "dbname": "queue_repository_test_ci"},
        )
        for info in cases:
            with self.subTest(info=info), self.assertRaises(RuntimeError):
                _validate_local_dsn("unused", lambda _dsn, value=info: value)


@unittest.skipUnless(os.getenv(_DSN_ENV), f"set {_DSN_ENV} untuk acceptance test PostgreSQL lokal")
class NeonQueuePostgresAcceptanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        try:
            import psycopg
            from psycopg.conninfo import conninfo_to_dict
            from psycopg import sql
        except ImportError as exc:
            raise unittest.SkipTest("psycopg v3 tidak terpasang") from exc

        cls.psycopg, cls.sql = psycopg, sql
        cls.dsn = os.environ[_DSN_ENV]
        _validate_local_dsn(cls.dsn, conninfo_to_dict)
        cls.schema = "qr_acceptance_" + uuid.uuid4().hex
        migration_dir = Path(__file__).resolve().parents[1] / "migrations" / "neon"
        cls.ddl = [
            (migration_dir / "0001_queue_repository_v1.sql").read_text(encoding="utf-8"),
            (migration_dir / "0002_ceo_decision_source_mirror.sql").read_text(encoding="utf-8"),
        ]

        # Create an isolated schema in an already-existing local test database.
        with psycopg.connect(cls.dsn, autocommit=True) as conn:
            conn.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(cls.schema)))
        try:
            with psycopg.connect(
                cls.dsn, autocommit=True, options=f"-c search_path={cls.schema}"
            ) as conn:
                # Each migration owns its explicit BEGIN/COMMIT boundary.
                for ddl in cls.ddl:
                    conn.execute(ddl)
        except Exception:
            with psycopg.connect(cls.dsn, autocommit=True) as conn:
                conn.execute(sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(sql.Identifier(cls.schema)))
            raise

        cls.repository = QueueRepository(connection_factory=cls._connect_in_schema)

    @classmethod
    def _connect_in_schema(cls):
        return cls.psycopg.connect(cls.dsn, options=f"-c search_path={cls.schema}")

    @classmethod
    def tearDownClass(cls) -> None:
        if getattr(cls, "schema", None):
            with cls.psycopg.connect(cls.dsn, autocommit=True) as conn:
                conn.execute(cls.sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(
                    cls.sql.Identifier(cls.schema)
                ))

    def setUp(self) -> None:
        # Outbox claim is intentionally global; isolate tests by clearing
        # pending events left by prior cases in this disposable schema.
        with self._raw() as conn:
            conn.execute("DELETE FROM production_outbox")
        self.batch_id = "batch-" + uuid.uuid4().hex
        self.job_id = "job-" + uuid.uuid4().hex
        self.repository.create_batch(
            [{"job_id": self.job_id, "topic": "Acceptance test", "pillar": "motorik",
              "age": "2-5 tahun"}],
            batch_id=self.batch_id, max_jobs=1,
        )

    @contextmanager
    def _raw(self):
        conn = self._connect_in_schema()
        try:
            yield conn
            # Match real transaction semantics: deferred constraints are checked
            # at COMMIT, and successful setup mutations must persist for the test.
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _scalar(self, query: str, params: tuple[Any, ...] = ()) -> Any:
        with self._raw() as conn:
            return conn.execute(query, params).fetchone()[0]

    def _claim(self, lease_seconds: int = 60) -> dict[str, Any]:
        claimed = self.repository.claim_next(
            self.batch_id, worker_id="acceptance-worker", lease_seconds=lease_seconds
        )
        self.assertIsNotNone(claimed)
        return claimed

    def test_migration_installs_schema_and_records_version(self):
        self.assertEqual(self._scalar("SELECT version FROM schema_migrations WHERE version='0001'"), "0001")
        self.assertEqual(self._scalar("SELECT version FROM schema_migrations WHERE version='0002'"), "0002")
        self.assertEqual(self._scalar(
            "SELECT count(*) FROM information_schema.tables WHERE table_schema=%s AND left(table_name, 11) = 'production_'",
            (self.schema,),
        ), 7)
        self.assertEqual(self._scalar(
            "SELECT count(*) FROM information_schema.columns WHERE table_schema=%s "
            "AND table_name='production_ceo_decisions' AND column_name IN "
            "('source_system','source_decision_id','idempotency_key','source_event_sha256',"
            "'source_signature_sha256','authenticated_actor','source_actor','source_decided_at',"
            "'video_file_id','manifest_file_id','package_sha256','method')",
            (self.schema,),
        ), 12)
        self.assertEqual(self._scalar(
            "SELECT count(*) FROM pg_indexes WHERE schemaname=%s AND indexname IN "
            "('uq_production_ceo_source_decision','uq_production_ceo_idempotency_key')",
            (self.schema,),
        ), 2)

    def test_per_job_transitions_do_not_increment_batch_revision(self):
        initial = self.repository.get_batch(self.batch_id)["revision"]
        self.assertEqual(initial, 0)

        claimed = self._claim()
        after_claim = self.repository.get_batch(self.batch_id)["revision"]
        self.assertEqual(after_claim, initial)

        self.repository.heartbeat(
            self.batch_id, self.job_id, worker_id="acceptance-worker",
            fencing_token=claimed["fencing_token"], lease_seconds=120,
        )
        self.assertEqual(self.repository.get_batch(self.batch_id)["revision"], initial)

        self.repository.complete(
            self.batch_id, self.job_id, {"asset_uri": "mock://revision-policy"},
            worker_id="acceptance-worker", fencing_token=claimed["fencing_token"],
        )
        self.assertEqual(self.repository.get_batch(self.batch_id)["revision"], initial)

    def test_create_claim_heartbeat_complete_and_ceo_decision(self):
        self.assertEqual(self.repository.get_job(self.batch_id, self.job_id)["status"], "queued")
        claimed = self._claim()
        self.assertEqual((claimed["status"], claimed["attempts"]), ("processing", 1))
        heartbeat = self.repository.heartbeat(
            self.batch_id, self.job_id, worker_id="acceptance-worker",
            fencing_token=claimed["fencing_token"], lease_seconds=120,
        )
        self.assertEqual(heartbeat["status"], "processing")

        result = {"asset_uri": "mock://video/final.mp4", "duration_seconds": 30}
        completed = self.repository.complete(
            self.batch_id, self.job_id, result, worker_id="acceptance-worker",
            fencing_token=claimed["fencing_token"],
        )
        self.assertEqual(completed["status"], "qc_passed")
        self.assertEqual(completed["result"], result)
        repeated = self.repository.complete(
            self.batch_id, self.job_id, result, worker_id="acceptance-worker",
            fencing_token=claimed["fencing_token"],
        )
        self.assertEqual(repeated["status"], "qc_passed")
        with self.assertRaises(QueueError) as stale:
            self.repository.complete(
                self.batch_id, self.job_id, result, worker_id="old-worker",
                fencing_token=claimed["fencing_token"],
            )
        self.assertEqual(stale.exception.code, "STALE_WORKER")

        self.assertEqual(self.repository.submit_for_ceo(self.batch_id, self.job_id)["status"], "waiting_ceo")
        audit_before_unverified_decision = self._scalar(
            "SELECT count(*) FROM production_audit_events WHERE batch_id=%s", (self.batch_id,)
        )
        with self.assertRaises(QueueError) as unverified:
            self.repository.decide_ceo(
                self.batch_id, self.job_id, approved=True, actor_id="ceo-test",
                decision_id="decision-" + uuid.uuid4().hex, reason="Acceptance test",
            )
        self.assertEqual(unverified.exception.code, "SOURCE_RECEIPT_REQUIRED")
        self.assertEqual(self.repository.get_job(self.batch_id, self.job_id)["status"], "waiting_ceo")
        self.assertEqual(self._scalar(
            "SELECT count(*) FROM production_audit_events WHERE batch_id=%s", (self.batch_id,)
        ), audit_before_unverified_decision)
        self.assertEqual(self._scalar(
            "SELECT count(*) FROM production_ceo_decisions WHERE batch_id=%s", (self.batch_id,)
        ), 0)

    def _signed_manifest(self, secret: str, actor: str, sha256: str = "a" * 64):
        import hashlib
        import hmac
        import json

        event = {
            "content_id": self.job_id,
            "decision": "approved",
            "decided_at": "2026-12-04T05:00:00+07:00",
            "decided_by": actor,
            "file_id": "drive-video-" + self.job_id,
            "manifest_file_id": "drive-manifest-" + self.job_id,
            "method": "dashboard",
            "sha256": sha256,
        }
        canonical = json.dumps(event, ensure_ascii=False, sort_keys=True,
                               separators=(",", ":")).encode("utf-8")
        return {
            "id": self.job_id, "status": "approved", "stage": "publisher",
            "video": {"file_id": event["file_id"], "sha256": sha256},
            "manifest_drive": {"file_id": event["manifest_file_id"]},
            "approval": {
                **event,
                "signature": hmac.new(secret.encode("utf-8"), canonical,
                                      hashlib.sha256).hexdigest(),
            },
        }

    def _record_video_artifact(self, sha256: str = "a" * 64, *, batch_id: str | None = None,
                               job_id: str | None = None):
        batch_id = batch_id or self.batch_id
        job_id = job_id or self.job_id
        uri = f"s3://kvp-staging-artifacts/jobs/{batch_id}/{job_id}/video/{sha256}"
        metadata = {
            "bucket": "kvp-staging-artifacts",
            "key": f"jobs/{batch_id}/{job_id}/video/{sha256}",
            "md5": "b" * 32,
            "size": 123,
            "content_type": "video/mp4",
        }
        with self._raw() as conn:
            conn.execute(
                """INSERT INTO production_artifacts
                   (batch_id,job_id,artifact_type,uri,checksum_sha256,metadata)
                   VALUES (%s,%s,'video',%s,%s,%s::jsonb)""",
                (batch_id, job_id, uri, sha256, __import__("json").dumps(metadata)),
            )
        return {"uri": uri, "bucket": metadata["bucket"], "key": metadata["key"],
                "sha256": sha256, "md5": metadata["md5"], "size": metadata["size"],
                "content_type": metadata["content_type"]}

    def test_verified_github_manifest_is_mirrored_once_and_job_is_approved(self):
        secret = "local-acceptance-secret-at-least-32-bytes"
        actor = "caca.sopandi@gmail.com"
        manifest = self._signed_manifest(secret, actor)
        claimed = self._claim()
        artifact_ref = self._record_video_artifact()
        self.repository.complete(
            self.batch_id, self.job_id,
            {"qc_passed": True, "artifact_type": "video",
             "artifact_ref": artifact_ref, "manifest": {"id": self.job_id}},
            worker_id="acceptance-worker", fencing_token=claimed["fencing_token"],
        )
        self.repository.submit_for_ceo(self.batch_id, self.job_id)
        first = self.repository._mirror_verified_manifest(
            self.batch_id, self.job_id, manifest,
            signing_secret=secret, expected_ceo_email=actor,
        )
        second = self.repository._mirror_verified_manifest(
            self.batch_id, self.job_id, manifest,
            signing_secret=secret, expected_ceo_email=actor,
        )
        self.assertEqual(first["status"], "approved")
        self.assertEqual(second["status"], "approved")
        self.assertEqual(self._scalar(
            "SELECT count(*) FROM production_ceo_decisions WHERE batch_id=%s AND job_id=%s",
            (self.batch_id, self.job_id),
        ), 1)
        self.assertEqual(self._scalar(
            "SELECT count(*) FROM production_audit_events WHERE batch_id=%s AND job_id=%s "
            "AND event_type='ceo_decision_mirrored'",
            (self.batch_id, self.job_id),
        ), 1)
        stored = self._scalar(
            "SELECT source_system FROM production_ceo_decisions WHERE batch_id=%s AND job_id=%s",
            (self.batch_id, self.job_id),
        )
        self.assertEqual(stored, "github_manifest_hmac")
        stored_receipt = self._scalar(
            "SELECT idempotency_key || E'\\n' || source_event_sha256 "
            "FROM production_ceo_decisions WHERE batch_id=%s AND job_id=%s",
            (self.batch_id, self.job_id),
        )
        stored_key, stored_event_hash = stored_receipt.split("\n", 1)
        self.assertEqual(stored_key, "ceo-manifest-v1:" + stored_event_hash)

        # A merely well-prefixed key must not pass the database constraint.
        with self.assertRaises(self.psycopg.errors.CheckViolation):
            with self._raw() as conn:
                # The production table is intentionally append-only. Disable
                # only that guard inside this disposable test transaction so
                # this test can independently exercise the CHECK constraint.
                # The expected CHECK violation rolls back this DDL as well.
                conn.execute(
                    "ALTER TABLE production_ceo_decisions "
                    "DISABLE TRIGGER trg_production_ceo_decisions_immutable"
                )
                conn.execute(
                    "UPDATE production_ceo_decisions SET idempotency_key=%s "
                    "WHERE batch_id=%s AND job_id=%s",
                    ("ceo-manifest-v1:" + "f" * 64, self.batch_id, self.job_id),
                )
        self.assertEqual(
            self._scalar(
                "SELECT idempotency_key FROM production_ceo_decisions "
                "WHERE batch_id=%s AND job_id=%s",
                (self.batch_id, self.job_id),
            ),
            stored_key,
        )

        # The same signed source decision cannot approve a second batch's job,
        # even when the job/content ID is identical across tenants/batches.
        second_batch = "batch-replay-" + uuid.uuid4().hex
        self.repository.create_batch(
            [{"job_id": self.job_id, "topic": "Cross-batch replay",
              "pillar": "motorik", "age": "2-5 tahun"}],
            batch_id=second_batch, max_jobs=1,
        )
        second_claim = self.repository.claim_next(
            second_batch, worker_id="acceptance-worker", lease_seconds=60,
        )
        second_artifact = self._record_video_artifact(batch_id=second_batch)
        self.repository.complete(
            second_batch, self.job_id,
            {"qc_passed": True, "artifact_type": "video",
             "artifact_ref": second_artifact, "manifest": {"id": self.job_id}},
            worker_id="acceptance-worker", fencing_token=second_claim["fencing_token"],
        )
        self.repository.submit_for_ceo(second_batch, self.job_id)
        with self.assertRaises(QueueError) as replay:
            self.repository._mirror_verified_manifest(
                second_batch, self.job_id, manifest,
                signing_secret=secret, expected_ceo_email=actor,
            )
        self.assertEqual(replay.exception.code, "IDEMPOTENCY_CONFLICT")
        self.assertEqual(self.repository.get_job(second_batch, self.job_id)["status"], "waiting_ceo")
        self.assertEqual(self._scalar(
            "SELECT count(*) FROM production_ceo_decisions WHERE batch_id=%s",
            (second_batch,),
        ), 0)

    def test_ceo_mirror_rejects_manifest_when_video_artifact_is_missing(self):
        secret = "local-acceptance-secret-at-least-32-bytes"
        actor = "caca.sopandi@gmail.com"
        manifest = self._signed_manifest(secret, actor)
        claimed = self._claim()
        artifact_ref = self._record_video_artifact()
        self.repository.complete(
            self.batch_id, self.job_id,
            {"qc_passed": True, "artifact_type": "video",
             "artifact_ref": artifact_ref, "manifest": {"id": self.job_id}},
            worker_id="acceptance-worker", fencing_token=claimed["fencing_token"],
        )
        self.repository.submit_for_ceo(self.batch_id, self.job_id)
        with self._raw() as conn:
            conn.execute(
                "DELETE FROM production_artifacts WHERE batch_id=%s AND job_id=%s AND artifact_type='video'",
                (self.batch_id, self.job_id),
            )
        with self.assertRaises(QueueError) as raised:
            self.repository._mirror_verified_manifest(
                self.batch_id, self.job_id, manifest,
                signing_secret=secret, expected_ceo_email=actor,
            )
        self.assertEqual(raised.exception.code, "SOURCE_ARTIFACT_NOT_FOUND")
        self.assertEqual(self.repository.get_job(self.batch_id, self.job_id)["status"], "waiting_ceo")

    def test_ceo_mirror_rejects_checksum_mismatch_with_recorded_video_artifact(self):
        secret = "local-acceptance-secret-at-least-32-bytes"
        actor = "caca.sopandi@gmail.com"
        manifest = self._signed_manifest(secret, actor)
        claimed = self._claim()
        artifact_ref = self._record_video_artifact()
        self.repository.complete(
            self.batch_id, self.job_id,
            {"qc_passed": True, "artifact_type": "video",
             "artifact_ref": artifact_ref, "manifest": {"id": self.job_id}},
            worker_id="acceptance-worker", fencing_token=claimed["fencing_token"],
        )
        self.repository.submit_for_ceo(self.batch_id, self.job_id)
        with self._raw() as conn:
            conn.execute(
                """UPDATE production_artifacts SET checksum_sha256=%s
                   WHERE batch_id=%s AND job_id=%s AND artifact_type='video'""",
                ("c" * 64, self.batch_id, self.job_id),
            )
        with self.assertRaises(QueueError) as raised:
            self.repository._mirror_verified_manifest(
                self.batch_id, self.job_id, manifest,
                signing_secret=secret, expected_ceo_email=actor,
            )
        self.assertEqual(raised.exception.code, "SOURCE_PACKAGE_MISMATCH")
        self.assertEqual(self.repository.get_job(self.batch_id, self.job_id)["status"], "waiting_ceo")

    def test_forged_github_manifest_cannot_change_waiting_ceo_job(self):
        secret = "local-acceptance-secret-at-least-32-bytes"
        claimed = self._claim()
        self.repository.complete(
            self.batch_id, self.job_id, {"asset_uri": "mock://forged"},
            worker_id="acceptance-worker", fencing_token=claimed["fencing_token"],
        )
        self.repository.submit_for_ceo(self.batch_id, self.job_id)
        with self.assertRaises(QueueError) as raised:
            self.repository._mirror_verified_manifest(
                self.batch_id, self.job_id,
                {"id": self.job_id, "status": "approved", "stage": "publisher"},
                signing_secret=secret, expected_ceo_email="caca.sopandi@gmail.com",
            )
        self.assertEqual(raised.exception.code, "INVALID_SOURCE_RECEIPT")
        self.assertEqual(self.repository.get_job(self.batch_id, self.job_id)["status"], "waiting_ceo")
        self.assertEqual(self._scalar(
            "SELECT count(*) FROM production_ceo_decisions WHERE batch_id=%s", (self.batch_id,)
        ), 0)

    def test_retry_exhaustion_closes_each_attempt_with_matching_outcome(self):
        statuses = []
        for attempt_no in (1, 2, 3):
            claimed = self._claim()
            self.assertEqual(claimed["attempts"], attempt_no)
            failed = self.repository.fail(
                self.batch_id, self.job_id, f"failure-{attempt_no}",
                worker_id="acceptance-worker", fencing_token=claimed["fencing_token"],
            )
            statuses.append(failed["status"])
        self.assertEqual(statuses, ["retry_pending", "retry_pending", "failed"])
        with self._raw() as conn:
            outcomes = conn.execute(
                "SELECT outcome FROM production_attempts WHERE batch_id=%s AND job_id=%s ORDER BY attempt_no",
                (self.batch_id, self.job_id),
            ).fetchall()
        self.assertEqual([row[0] for row in outcomes], ["retry_pending", "retry_pending", "failed"])

    def test_recover_stale_closes_attempt_and_invalidates_old_worker(self):
        claimed = self._claim()
        with self._raw() as conn:
            conn.execute(
                "UPDATE production_jobs SET lease_expires_at=clock_timestamp()-interval '1 second' "
                "WHERE batch_id=%s AND job_id=%s", (self.batch_id, self.job_id),
            )
        recovered = self.repository.recover_stale(self.batch_id, limit=1)
        self.assertEqual(len(recovered), 1)
        self.assertEqual(recovered[0]["status"], "retry_pending")
        self.assertEqual(self._scalar(
            "SELECT outcome FROM production_attempts WHERE batch_id=%s AND job_id=%s",
            (self.batch_id, self.job_id),
        ), "lease_expired")
        with self.assertRaises(QueueError) as stale:
            self.repository.complete(
                self.batch_id, self.job_id, {"asset_uri": "mock://stale"},
                worker_id="acceptance-worker", fencing_token=claimed["fencing_token"],
            )
        self.assertEqual(stale.exception.code, "STALE_WORKER")

    def test_recover_stale_without_batch_id_is_global_and_respects_limit(self):
        # Three independent batches prove the unscoped recovery path scans globally
        # while applying one total bound, rather than a per-batch bound.
        claimed_by_batch = {}
        for index in range(3):
            batch_id = f"global-stale-{index}-" + uuid.uuid4().hex
            job_id = f"global-job-{index}-" + uuid.uuid4().hex
            self.repository.create_batch(
                [{"job_id": job_id, "topic": "Global stale acceptance",
                  "pillar": "motorik", "age": "2-5 tahun"}],
                batch_id=batch_id, max_jobs=1,
            )
            claimed_by_batch[batch_id] = self.repository.claim_next(
                batch_id, worker_id=f"global-worker-{index}", lease_seconds=60
            )
            self.assertIsNotNone(claimed_by_batch[batch_id])
            with self._raw() as conn:
                conn.execute(
                    "UPDATE production_jobs SET lease_expires_at=clock_timestamp()-interval '1 second' "
                    "WHERE batch_id=%s AND job_id=%s",
                    (batch_id, job_id),
                )

        recovered = self.repository.recover_stale(limit=2)
        self.assertEqual(len(recovered), 2)
        recovered_ids = {item["batch_id"] for item in recovered}
        self.assertEqual(len(recovered_ids), 2)

        # Exactly one of the three expired jobs remains processing because of
        # the global limit. Recovered attempts are closed as lease_expired.
        remaining = [
            batch_id for batch_id in claimed_by_batch if batch_id not in recovered_ids
        ]
        self.assertEqual(len(remaining), 1)
        for batch_id, claimed in claimed_by_batch.items():
            job_id = next(
                item["job_id"] for item in (
                    self.repository.list_jobs(batch_id)
                )
            )
            status = self.repository.get_job(batch_id, job_id)["status"]
            if batch_id in recovered_ids:
                self.assertEqual(status, "retry_pending")
                self.assertEqual(self._scalar(
                    "SELECT outcome FROM production_attempts WHERE batch_id=%s AND job_id=%s",
                    (batch_id, job_id),
                ), "lease_expired")
                with self.assertRaises(QueueError) as stale:
                    self.repository.complete(
                        batch_id, job_id, {"asset_uri": "mock://stale-global"},
                        worker_id=claimed["worker_id"],
                        fencing_token=claimed["fencing_token"],
                    )
                self.assertEqual(stale.exception.code, "STALE_WORKER")
            else:
                self.assertEqual(status, "processing")
                self.assertEqual(self._scalar(
                    "SELECT count(*) FROM production_attempts WHERE batch_id=%s AND job_id=%s "
                    "AND finished_at IS NULL",
                    (batch_id, job_id),
                ), 1)

    def test_batch_first_lock_allows_only_one_active_job_per_batch(self):
        second_job = "job-" + uuid.uuid4().hex
        with self._raw() as conn:
            conn.execute("UPDATE production_batches SET max_jobs=2 WHERE batch_id=%s", (self.batch_id,))
            conn.execute(
                "INSERT INTO production_jobs(batch_id,job_id,ordinal,topic,pillar,age) "
                "VALUES (%s,%s,1,'Second acceptance job','motorik','2-5 tahun')",
                (self.batch_id, second_job),
            )
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [
                pool.submit(self.repository.claim_next, self.batch_id,
                            worker_id=f"worker-{index}", lease_seconds=60)
                for index in range(2)
            ]
            results = [future.result(timeout=20) for future in futures]
        self.assertEqual(sum(result is not None for result in results), 1)
        self.assertEqual(self._scalar(
            "SELECT count(*) FROM production_jobs WHERE batch_id=%s AND status='processing'",
            (self.batch_id,),
        ), 1)

    def test_deferred_trigger_rejects_processing_job_without_open_attempt_and_rolls_back(self):
        self._claim()
        with self.assertRaises(Exception) as raised:
            with self._raw() as conn:
                conn.execute(
                    "UPDATE production_attempts SET finished_at=clock_timestamp(),outcome='succeeded' "
                    "WHERE batch_id=%s AND job_id=%s AND finished_at IS NULL",
                    (self.batch_id, self.job_id),
                )
        self.assertEqual(getattr(raised.exception, "sqlstate", None), "23514")
        self.assertEqual(self._scalar(
            "SELECT count(*) FROM production_attempts WHERE batch_id=%s AND job_id=%s AND finished_at IS NULL",
            (self.batch_id, self.job_id),
        ), 1)
        self.assertEqual(self.repository.get_job(self.batch_id, self.job_id)["status"], "processing")

    def test_deferred_trigger_rejects_mismatched_closed_attempt_outcome(self):
        self._claim()
        with self.assertRaises(Exception) as raised:
            with self._raw() as conn:
                conn.execute(
                    "UPDATE production_jobs SET status='retry_pending',worker_id=NULL,lease_expires_at=NULL "
                    "WHERE batch_id=%s AND job_id=%s", (self.batch_id, self.job_id),
                )
                conn.execute(
                    "UPDATE production_attempts SET finished_at=clock_timestamp(),outcome='succeeded' "
                    "WHERE batch_id=%s AND job_id=%s AND finished_at IS NULL",
                    (self.batch_id, self.job_id),
                )
        self.assertEqual(getattr(raised.exception, "sqlstate", None), "23514")
        self.assertEqual(self.repository.get_job(self.batch_id, self.job_id)["status"], "processing")
        self.assertEqual(self._scalar(
            "SELECT count(*) FROM production_attempts WHERE batch_id=%s AND job_id=%s AND finished_at IS NULL",
            (self.batch_id, self.job_id),
        ), 1)

    def test_adapter_rolls_back_job_update_if_attempt_close_returns_zero_rows(self):
        claimed = self._claim()
        with self._raw() as conn:
            conn.execute(
                "CREATE FUNCTION test_skip_attempt_close() RETURNS trigger "
                "LANGUAGE plpgsql AS $$ BEGIN RETURN NULL; END; $$"
            )
            conn.execute(
                "CREATE TRIGGER zz_test_skip_attempt_close BEFORE UPDATE ON production_attempts "
                "FOR EACH ROW EXECUTE FUNCTION test_skip_attempt_close()"
            )
        try:
            with self.assertRaises(QueueError) as raised:
                self.repository.complete(
                    self.batch_id, self.job_id, {"asset_uri": "mock://rollback"},
                    worker_id="acceptance-worker", fencing_token=claimed["fencing_token"],
                )
            self.assertEqual(raised.exception.code, "ATTEMPT_INTEGRITY")
            self.assertEqual(
                self.repository.get_job(self.batch_id, self.job_id)["status"], "processing"
            )
            self.assertEqual(self._scalar(
                "SELECT count(*) FROM production_attempts WHERE batch_id=%s AND job_id=%s "
                "AND finished_at IS NULL", (self.batch_id, self.job_id)
            ), 1)
        finally:
            with self._raw() as conn:
                conn.execute(
                    "DROP TRIGGER IF EXISTS zz_test_skip_attempt_close ON production_attempts"
                )
                conn.execute("DROP FUNCTION IF EXISTS test_skip_attempt_close()")

    def test_deferred_trigger_rejects_empty_batch(self):
        empty_batch = "empty-" + uuid.uuid4().hex
        with self.assertRaises(Exception) as raised:
            with self._raw() as conn:
                conn.execute(
                    "INSERT INTO production_batches(batch_id,max_jobs) VALUES (%s,1)", (empty_batch,)
                )
        self.assertEqual(getattr(raised.exception, "sqlstate", None), "23514")
        self.assertEqual(self._scalar(
            "SELECT count(*) FROM production_batches WHERE batch_id=%s", (empty_batch,)
        ), 0)

    def test_job_and_batch_identity_columns_are_immutable(self):
        with self.assertRaises(Exception) as job_error:
            with self._raw() as conn:
                conn.execute(
                    "UPDATE production_jobs SET job_id=%s WHERE batch_id=%s AND job_id=%s",
                    ("renamed-job", self.batch_id, self.job_id),
                )
        self.assertEqual(getattr(job_error.exception, "sqlstate", None), "55000")
        with self.assertRaises(Exception) as batch_error:
            with self._raw() as conn:
                conn.execute(
                    "UPDATE production_batches SET batch_id=%s WHERE batch_id=%s",
                    ("renamed-batch", self.batch_id),
                )
        self.assertEqual(getattr(batch_error.exception, "sqlstate", None), "55000")


    def _complete_with_artifact(self):
        claimed = self._claim()
        artifact_ref = {
            "uri": f"s3://kvp-staging-artifacts/jobs/{self.batch_id}/{self.job_id}/video/" + "a" * 64,
            "bucket": "kvp-staging-artifacts",
            "key": f"jobs/{self.batch_id}/{self.job_id}/video/" + "a" * 64,
            "sha256": "a" * 64,
            "md5": "b" * 32,
            "size": 1234,
            "content_type": "video/mp4",
        }
        result = {"qc_passed": True, "artifact_type": "video", "artifact_ref": artifact_ref,
                  "manifest": {"id": self.job_id, "title": "Acceptance", "stage": "arsip", "status": "ok"}}
        completed = self.repository.complete(
            self.batch_id, self.job_id, result,
            worker_id=claimed["worker_id"], fencing_token=claimed["fencing_token"],
        )
        self.assertEqual(completed["status"], "qc_passed")
        return result, artifact_ref, claimed

    def test_qc_completion_atomically_persists_artifact_and_outbox(self):
        result, artifact_ref, claimed = self._complete_with_artifact()
        self.assertEqual(self._scalar(
            "SELECT count(*) FROM production_artifacts WHERE batch_id=%s AND job_id=%s",
            (self.batch_id, self.job_id),
        ), 1)
        self.assertEqual(self._scalar(
            "SELECT count(*) FROM production_outbox WHERE batch_id=%s AND job_id=%s "
            "AND event_type='drive_review_handoff' AND status='pending'",
            (self.batch_id, self.job_id),
        ), 1)
        # Matching completion is idempotent; a conflicting result is rejected.
        repeated = self.repository.complete(
            self.batch_id, self.job_id, result,
            worker_id=claimed["worker_id"], fencing_token=claimed["fencing_token"],
        )
        self.assertEqual(repeated["status"], "qc_passed")
        with self.assertRaises(QueueError):
            self.repository.complete(
                self.batch_id, self.job_id, {**result, "unexpected": True},
                worker_id=claimed["worker_id"], fencing_token=claimed["fencing_token"],
            )
        self.assertEqual(self._scalar(
            "SELECT count(*) FROM production_outbox WHERE batch_id=%s AND job_id=%s",
            (self.batch_id, self.job_id),
        ), 1)
        self.assertTrue(artifact_ref["uri"].startswith("s3://kvp-staging-artifacts/"))

    def test_outbox_claim_heartbeat_and_drive_handoff_are_fenced_and_atomic(self):
        self._complete_with_artifact()
        event = self.repository.claim_outbox_next(
            worker_id="drive-worker", lease_seconds=60,
            event_types=["drive_review_handoff"],
        )
        self.assertIsNotNone(event)
        self.assertEqual(event["status"], "processing")
        renewed = self.repository.heartbeat_outbox(
            event["outbox_id"], worker_id="drive-worker",
            fencing_token=event["fencing_token"], lease_seconds=90,
        )
        self.assertEqual(renewed["fencing_token"], event["fencing_token"])
        receipt = {"manifest_id": "mock-manifest-1", "files": ["mock-drive-file-1"]}
        delivered = self.repository.complete_drive_handoff(
            event["outbox_id"], worker_id="drive-worker",
            fencing_token=event["fencing_token"], drive_receipt=receipt,
        )
        self.assertEqual(delivered["status"], "delivered")
        replayed = self.repository.complete_drive_handoff(
            event["outbox_id"], worker_id="any-worker",
            fencing_token=event["fencing_token"], drive_receipt=receipt,
        )
        self.assertEqual(replayed["status"], "delivered")
        with self.assertRaises(QueueError) as conflict:
            self.repository.complete_drive_handoff(
                event["outbox_id"], worker_id="any-worker",
                fencing_token=event["fencing_token"], drive_receipt={"manifest_id": "different"},
            )
        self.assertEqual(conflict.exception.code, "IDEMPOTENCY_CONFLICT")
        self.assertEqual(self.repository.get_job(self.batch_id, self.job_id)["status"], "waiting_ceo")
        self.assertEqual(self._scalar(
            "SELECT count(*) FROM production_audit_events WHERE batch_id=%s "
            "AND event_type='drive_handoff_completed' AND to_status='waiting_ceo'",
            (self.batch_id,),
        ), 1)
        # Handoff is not CEO approval.
        self.assertEqual(self._scalar(
            "SELECT count(*) FROM production_ceo_decisions WHERE batch_id=%s", (self.batch_id,)
        ), 0)

    def test_stale_outbox_lease_is_recovered_and_old_worker_is_fenced(self):
        self._complete_with_artifact()
        event = self.repository.claim_outbox_next(worker_id="expired-worker", lease_seconds=60)
        self.assertIsNotNone(event)
        with self._raw() as conn:
            conn.execute(
                "UPDATE production_outbox SET lease_expires_at=clock_timestamp()-interval '1 second' "
                "WHERE outbox_id=%s", (event["outbox_id"],),
            )
        recovered = self.repository.recover_stale_outbox(limit=5, retry_after_seconds=1)
        self.assertEqual(len(recovered), 1)
        self.assertEqual(recovered[0]["status"], "failed")
        with self.assertRaises(QueueError) as stale:
            self.repository.complete_drive_handoff(
                event["outbox_id"], worker_id="expired-worker",
                fencing_token=event["fencing_token"], drive_receipt={"manifest_id": "stale"},
            )
        self.assertEqual(stale.exception.code, "STALE_WORKER")
        with self._raw() as conn:
            conn.execute(
                "UPDATE production_outbox SET available_at=clock_timestamp()-interval '1 second' "
                "WHERE outbox_id=%s", (event["outbox_id"],),
            )
        retried = self.repository.claim_outbox_next(worker_id="new-worker", lease_seconds=60)
        self.assertEqual(retried["outbox_id"], event["outbox_id"])
        self.assertGreater(retried["fencing_token"], event["fencing_token"])
        # Once a new worker owns a higher fencing token, every mutating
        # operation from the previous worker must remain rejected.
        with self.assertRaises(QueueError) as stale_heartbeat:
            self.repository.heartbeat_outbox(
                event["outbox_id"], worker_id="expired-worker",
                fencing_token=event["fencing_token"], lease_seconds=60,
            )
        self.assertEqual(stale_heartbeat.exception.code, "STALE_WORKER")
        with self.assertRaises(QueueError) as stale_fail:
            self.repository.fail_outbox(
                event["outbox_id"], worker_id="expired-worker",
                fencing_token=event["fencing_token"], error="late failure",
            )
        self.assertEqual(stale_fail.exception.code, "STALE_WORKER")
        with self.assertRaises(QueueError) as stale_complete:
            self.repository.complete_drive_handoff(
                event["outbox_id"], worker_id="expired-worker",
                fencing_token=event["fencing_token"],
                drive_receipt={"manifest_id": "late receipt"},
            )
        self.assertEqual(stale_complete.exception.code, "STALE_WORKER")
        self.assertEqual(self._scalar(
            "SELECT status FROM production_outbox WHERE outbox_id=%s",
            (event["outbox_id"],),
        ), "processing")
        self.assertEqual(self._scalar(
            "SELECT locked_by FROM production_outbox WHERE outbox_id=%s",
            (event["outbox_id"],),
        ), "new-worker")
        self.assertEqual(self._scalar(
            "SELECT fencing_token FROM production_outbox WHERE outbox_id=%s",
            (event["outbox_id"],),
        ), retried["fencing_token"])

    def test_artifact_conflict_rolls_back_qc_completion(self):
        claimed = self._claim()
        bad_ref = {
            "uri": f"s3://different-bucket/jobs/{self.batch_id}/{self.job_id}/video/" + "c" * 64,
            "bucket": "other-bucket",
            "key": f"jobs/{self.batch_id}/{self.job_id}/video/" + "c" * 64,
            "sha256": "c" * 64, "md5": "d" * 32, "size": 10,
            "content_type": "video/mp4",
        }
        with self.assertRaises(QueueError) as invalid:
            self.repository.complete(
                self.batch_id, self.job_id,
                {"qc_passed": True, "artifact_type": "video", "artifact_ref": bad_ref,
                 "manifest": {"id": self.job_id, "title": "Acceptance"}},
                worker_id=claimed["worker_id"], fencing_token=claimed["fencing_token"],
            )
        self.assertEqual(invalid.exception.code, "INVALID_ARGUMENT")
        self.assertEqual(self.repository.get_job(self.batch_id, self.job_id)["status"], "processing")
        self.assertEqual(self._scalar(
            "SELECT count(*) FROM production_outbox WHERE batch_id=%s", (self.batch_id,)
        ), 0)

if __name__ == "__main__":
    unittest.main()
