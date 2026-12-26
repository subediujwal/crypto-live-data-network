"""PostgreSQL implementation of the scan-job store contract.

Loaded only when SCAN_JOB_STORAGE=postgres is explicitly selected. SQL
translation is intentionally narrow and covered by the PostgreSQL integration
suite; SQLite remains the reference implementation for local development.
"""
from __future__ import annotations

import os
import re
import threading
import time
import uuid
from urllib.parse import parse_qs, urlparse

from app.scan_jobs import (
    ActiveScanExists,
    MAX_CHECKPOINT_BYTES,
    MAX_PAYLOAD_BYTES,
    ScanJobStore,
    _json_bytes,
    _restore_futures_checkpoint,
    utc_now,
)


class _HybridRow(dict):
    """Dictionary-style row that also supports the positional access used by migrations."""

    def __init__(self, items):
        super().__init__(items)
        self._values = tuple(value for _, value in items)

    def __getitem__(self, key):
        if isinstance(key, int):
            return self._values[key]
        return super().__getitem__(key)


def _hybrid_row_factory(cursor):
    if cursor.description is None:
        return lambda row: row
    columns = tuple(column.name for column in cursor.description)
    return lambda row: _HybridRow(zip(columns, row))


class _PostgresConnection:
    """Small psycopg connection facade for the existing synchronous store methods."""

    _placeholder = re.compile(r"\?")
    
    def __init__(self, connection, release):
        self._connection = connection
        self._release = release

    @property
    def in_transaction(self):
        from psycopg.pq import TransactionStatus
        return self._connection.info.transaction_status != TransactionStatus.IDLE

    def execute(self, query, params=()):
        sql = query.strip()
        if sql.upper() in {"BEGIN", "BEGIN IMMEDIATE"}:
            # psycopg starts a transaction implicitly on the first statement
            # when autocommit is disabled. SELECT 1 establishes that boundary
            # without issuing a nested SQL BEGIN (and without PostgreSQL warnings).
            return self._connection.execute("SELECT 1")
        sql = re.sub(r"\bIS\s+\?", "IS NOT DISTINCT FROM ?", sql, flags=re.IGNORECASE)
        sql = sql.replace(
            "WHERE market_json != excluded.market_json OR section_json != excluded.section_json",
            "WHERE scan_job_candle_sections.market_json IS DISTINCT FROM excluded.market_json OR scan_job_candle_sections.section_json IS DISTINCT FROM excluded.section_json",
        )
        sql = sql.replace("LIMIT -1 OFFSET ?", "LIMIT ALL OFFSET ?")
        sql = self._placeholder.sub("%s", sql)
        return self._connection.execute(sql, params)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        try:
            return self._connection.__exit__(exc_type, exc, traceback)
        finally:
            self._release()


class PostgresScanJobStore(ScanJobStore):
    """Cross-process-safe PostgreSQL store with a bounded per-process connection count."""

    def __init__(self, database_url: str | None = None):
        self.database_url = (database_url or os.getenv("DATABASE_URL", "")).strip()
        if not self.database_url:
            raise RuntimeError("SCAN_JOB_STORAGE=postgres requires DATABASE_URL.")
        parsed = urlparse(self.database_url)
        if parsed.scheme not in {"postgres", "postgresql"} or not parsed.hostname:
            raise RuntimeError("DATABASE_URL must be a PostgreSQL connection URL.")
        local_hosts = {"localhost", "127.0.0.1", "::1"}
        if parsed.hostname in local_hosts and os.getenv("APP_ENV") != "test":
            raise RuntimeError("Local PostgreSQL URLs are allowed only with APP_ENV=test.")
        if parsed.hostname not in local_hosts:
            ssl_modes = parse_qs(parsed.query).get("sslmode", [])
            if not ssl_modes or ssl_modes[-1].lower() not in {"require", "verify-ca", "verify-full"}:
                raise RuntimeError("Remote PostgreSQL connections must explicitly require TLS (sslmode=require or stronger).")
        self._lock = threading.RLock()
        self._connections = threading.BoundedSemaphore(5)
        self.database_path = None
        self._initialize()

    def _connect(self):
        try:
            import psycopg
        except ImportError as exc:
            raise RuntimeError("PostgreSQL storage requires the optional 'postgres' dependency.") from exc
        if not self._connections.acquire(timeout=5):
            raise RuntimeError("PostgreSQL scan-job connection capacity is temporarily exhausted.")
        try:
            connection = psycopg.connect(
                self.database_url,
                connect_timeout=5,
                row_factory=_hybrid_row_factory,
            )
            return _PostgresConnection(connection, self._connections.release)
        except Exception:
            self._connections.release()
            raise

    def _initialize(self):
        # Migrations run transactionally under a PostgreSQL advisory lock. Errors
        # propagate: there is deliberately no SQLite fallback.
        from scripts.migrate_scan_jobs import apply_migrations
        apply_migrations(self.database_url)
        with self._connect() as db:
            row = db.execute(
                "SELECT version FROM scan_job_migrations ORDER BY version DESC LIMIT 1"
            ).fetchone()
            if row is None or row["version"] != 1:
                raise RuntimeError("Unsupported PostgreSQL scan-job schema version.")
            lock = db.execute("SELECT lock_name FROM scan_job_admission_lock WHERE lock_name='global'").fetchone()
            if lock is None:
                raise RuntimeError("PostgreSQL scan-job admission lock is missing; refusing to start.")

    def create_or_get(self, payload: dict, request_key: str | None = None) -> tuple[dict, bool]:
        payload_json = _json_bytes(payload, MAX_PAYLOAD_BYTES)
        now = utc_now()
        scan_id = str(uuid.uuid4())
        initial = {"schema_version": 1, "current_stage": "queued", "updated_at": now}
        checkpoint_json = _json_bytes(initial, MAX_CHECKPOINT_BYTES)
        progress_json = _json_bytes({"stage": "queued", "completed": 0, "total": 1}, 4096)
        with self._lock, self._connect() as db:
            db.execute("BEGIN")
            try:
                # Serialize idempotency and active-job admission across every API
                # instance. This lock and insert share one database transaction.
                db.execute(
                    "SELECT lock_name FROM scan_job_admission_lock WHERE lock_name='global' FOR UPDATE"
                ).fetchone()
                if request_key:
                    existing = db.execute(
                        "SELECT * FROM scan_jobs WHERE request_key=?", (request_key,)
                    ).fetchone()
                    if existing:
                        db.execute("COMMIT")
                        return self._public(existing), False
                active = db.execute(
                    "SELECT * FROM scan_jobs WHERE state IN ('queued','running') ORDER BY created_at LIMIT 1"
                ).fetchone()
                if active:
                    db.execute("ROLLBACK")
                    raise ActiveScanExists(self._public(active))
                db.execute(
                    """
                    INSERT INTO scan_jobs(
                        scan_id,state,request_key,payload_json,checkpoint_json,
                        progress_json,created_at,updated_at
                    ) VALUES(?,?,?,?,?,?,?,?)
                    """,
                    (scan_id, "queued", request_key, payload_json, checkpoint_json, progress_json, now, now),
                )
                row = db.execute("SELECT * FROM scan_jobs WHERE scan_id=?", (scan_id,)).fetchone()
                db.execute("COMMIT")
                return self._public(row), True
            except Exception:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                raise

    def claim_next(self) -> dict | None:
        now = utc_now()
        with self._lock, self._connect() as db:
            db.execute("BEGIN")
            row = db.execute(
                "SELECT * FROM scan_jobs WHERE state='queued' ORDER BY created_at, scan_id LIMIT 1 FOR UPDATE SKIP LOCKED"
            ).fetchone()
            if row is None:
                db.execute("COMMIT")
                return None
            changed = db.execute(
                """
                UPDATE scan_jobs SET state='running', started_at=COALESCE(started_at,?),
                    heartbeat_at_unix=?, updated_at=?, progress_json=?
                WHERE scan_id=? AND state='queued'
                """,
                (
                    now,
                    time.time(),
                    now,
                    _json_bytes({"stage": "starting", "completed": 0, "total": 1}, 4096),
                    row["scan_id"],
                ),
            ).rowcount
            if changed != 1:
                db.execute("ROLLBACK")
                return None
            claimed = db.execute("SELECT * FROM scan_jobs WHERE scan_id=?", (row["scan_id"],)).fetchone()
            output = self._public(claimed, include_payload=True)
            payload = output.get("payload") if isinstance(output, dict) else None
            if isinstance(payload, dict) and payload.get("scanner_type") == "binance_usdm_futures":
                output["checkpoint"] = _restore_futures_checkpoint(db, row["scan_id"], output["checkpoint"])
            db.execute("COMMIT")
            return output
