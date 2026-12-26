"""SQLite-backed durable scan-job records and a single-process worker.

The database stores bounded request metadata and progress summaries only. The
scanner's current monolithic analysis function cannot resume inside a candidate
batch; interrupted jobs are safely retried from the beginning, at most twice.
"""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
import json
import logging
import os
from pathlib import Path
import sqlite3
import threading
import time
import uuid
from typing import Callable

SCHEMA_VERSION = 3
MAX_PAYLOAD_BYTES = 32_768
MAX_CHECKPOINT_BYTES = 16_777_216
MAX_CANDLE_SECTION_BYTES = 1_000_000
MAX_RETAINED_SCAN_JOBS = 25
HEARTBEAT_SECONDS = 10
STALE_AFTER_SECONDS = 60
MAX_RESUMES = 2
TERMINAL_STATES = {"completed", "failed", "cancelled"}
_LOGGER = logging.getLogger(__name__)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _json_bytes(value: object, limit: int) -> str:
    encoded = json.dumps(value, separators=(",", ":"), sort_keys=True)
    if len(encoded.encode("utf-8")) > limit:
        raise ValueError("Stored scan-job data exceeds the configured size limit.")
    return encoded


def _decode(value: str | None, default):
    if not value:
        return default
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return default


def _upsert_futures_candle_sections(db, scan_id: str, markets) -> int:
    """Store raw candle sections as independently replaceable symbol/interval rows."""
    if isinstance(markets, dict):
        iterable = markets.items()
    elif isinstance(markets, list):
        iterable = (
            (market.get("symbol"), market)
            for market in markets if isinstance(market, dict)
        )
    else:
        return 0

    written = 0
    for symbol, market in iterable:
        if not isinstance(symbol, str) or not isinstance(market, dict):
            continue
        candles = market.get("candles")
        if not isinstance(candles, dict):
            continue
        metadata = {key: value for key, value in market.items() if key != "candles"}
        metadata_json = _json_bytes(metadata, 16_384)
        for interval, section in candles.items():
            if not isinstance(interval, str) or not isinstance(section, dict):
                continue
            section_json = _json_bytes(section, MAX_CANDLE_SECTION_BYTES)
            changed = db.execute(
                """
                INSERT INTO scan_job_candle_sections(
                    scan_id, symbol, interval, market_json, section_json, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(scan_id, symbol, interval) DO UPDATE SET
                    market_json=excluded.market_json,
                    section_json=excluded.section_json,
                    updated_at=excluded.updated_at
                WHERE market_json != excluded.market_json OR section_json != excluded.section_json
                """,
                (scan_id, symbol, interval, metadata_json, section_json, utc_now()),
            ).rowcount
            written += changed
    return written


def _restore_futures_checkpoint(db, scan_id: str, checkpoint: dict) -> dict:
    """Rehydrate the scanner's expected in-memory map from normalized SQLite rows."""
    futures_scan = checkpoint.get("futures_scan") if isinstance(checkpoint, dict) else None
    if not isinstance(futures_scan, dict):
        return checkpoint
    # An empty map is a deliberate compact marker used by the scanner's final
    # checkpoint; normalized candle rows still need rehydrating after a restart.
    existing = futures_scan.get("results_by_symbol")
    if isinstance(existing, dict) and existing:
        return checkpoint
    rows = db.execute(
        "SELECT symbol, interval, market_json, section_json FROM scan_job_candle_sections WHERE scan_id=?",
        (scan_id,),
    ).fetchall()
    restored = {}
    for row in rows:
        symbol = row["symbol"]
        market = restored.setdefault(symbol, {**_decode(row["market_json"], {}), "candles": {}})
        market["candles"][row["interval"]] = _decode(row["section_json"], {})
    futures_scan["results_by_symbol"] = restored
    return checkpoint


def _prune_terminal_jobs(db) -> None:
    db.execute("""
        DELETE FROM scan_jobs
        WHERE scan_id IN (
            SELECT scan_id FROM scan_jobs
            WHERE state IN ('completed','failed','cancelled')
            ORDER BY COALESCE(completed_at, updated_at) DESC, scan_id DESC
            LIMIT -1 OFFSET ?
        )
    """, (MAX_RETAINED_SCAN_JOBS,))


def _restore_futures_result_candles(db, scan_id: str, result: dict) -> dict:
    """Rehydrate raw candle sections removed from a completed report's JSON envelope."""
    scan = result.get("scan") if isinstance(result, dict) else None
    if not isinstance(scan, dict) or not isinstance(scan.get("results"), list):
        return result
    markets = {}
    for market in scan["results"]:
        if isinstance(market, dict) and isinstance(market.get("symbol"), str):
            markets[market["symbol"]] = market
            market.setdefault("candles", {})
    rows = db.execute(
        "SELECT symbol, interval, market_json, section_json FROM scan_job_candle_sections WHERE scan_id=?",
        (scan_id,),
    ).fetchall()
    for row in rows:
        market = markets.get(row["symbol"])
        if market is None:
            market = {**_decode(row["market_json"], {}), "candles": {}}
            scan["results"].append(market)
            markets[row["symbol"]] = market
        market.setdefault("candles", {})[row["interval"]] = _decode(row["section_json"], {})
    return result


_FUTURES_INTERVAL_MS = {"15m": 900_000, "1h": 3_600_000, "4h": 14_400_000}


def _expire_futures_result(result: dict, *, now_ms: int | None = None) -> dict:
    """Return a read-time copy with expired Futures candles/signals made unavailable."""
    if not isinstance(result, dict) or result.get("scanner_type") != "binance_usdm_futures":
        return result
    now_ms = int(time.time() * 1000) if now_ms is None else now_ms
    if isinstance(now_ms, bool) or not isinstance(now_ms, int) or now_ms <= 0:
        raise ValueError("now_ms must be a positive integer")

    expired_symbols = []
    scan = result.get("scan")
    if isinstance(scan, dict) and isinstance(scan.get("results"), list):
        for market in scan["results"]:
            if not isinstance(market, dict):
                continue
            candles = market.get("candles")
            if not isinstance(candles, dict):
                continue
            for interval, section in candles.items():
                step = _FUTURES_INTERVAL_MS.get(interval)
                if step is None or not isinstance(section, dict):
                    continue
                rows = section.get("data")
                latest = rows[-1] if isinstance(rows, list) and rows else None
                close_ms = latest.get("close_time_ms") if isinstance(latest, dict) else None
                if isinstance(close_ms, int) and not isinstance(close_ms, bool) and now_ms > close_ms + 2 * step:
                    section["status"] = "stale"
                    freshness = section.get("freshness")
                    if isinstance(freshness, dict):
                        freshness["status"] = "stale"
                        freshness["age_ms"] = now_ms - close_ms
                    section["error"] = {
                        "message": "Stored candle data expired after its two-interval freshness window.",
                        "reason": "stored_candle_expired",
                    }

    signals = result.get("signals")
    if not isinstance(signals, dict) or not isinstance(signals.get("results"), list):
        return result

    rows = signals["results"]
    for item in rows:
        if not isinstance(item, dict) or item.get("signal_status") not in ("candidate", "wait"):
            continue
        expiry = item.get("valid_until_ms")
        expired = (
            not isinstance(expiry, int)
            or isinstance(expiry, bool)
            or now_ms > expiry
        )
        if not expired:
            continue

        reason = "research_result_expiry_missing" if not isinstance(expiry, int) or isinstance(expiry, bool) else "research_result_expired"
        item["signal"] = "WAIT"
        item["signal_status"] = "unavailable"
        item["signal_eligible"] = False
        reasons = item.get("reasons") if isinstance(item.get("reasons"), list) else []
        if reason not in reasons:
            reasons.append(reason)
        item["reasons"] = reasons
        expired_symbols.append(item.get("symbol"))

        timeframes = item.get("timeframes")
        if isinstance(timeframes, dict):
            for interval, timeframe in timeframes.items():
                step = _FUTURES_INTERVAL_MS.get(interval)
                if step is None or not isinstance(timeframe, dict):
                    continue
                close_ms = timeframe.get("close_time_ms")
                if isinstance(close_ms, int) and not isinstance(close_ms, bool) and now_ms > close_ms + 2 * step:
                    quality = timeframe.get("quality_report")
                    if isinstance(quality, dict):
                        quality["status"] = "invalid"
                        quality_reasons = quality.get("reasons") if isinstance(quality.get("reasons"), list) else []
                        if "latest_candle_stale_or_future" not in quality_reasons:
                            quality_reasons.append("latest_candle_stale_or_future")
                        quality["reasons"] = quality_reasons
                    freshness = timeframe.get("freshness")
                    if isinstance(freshness, dict):
                        freshness["status"] = "stale"
                        freshness["age_ms"] = now_ms - close_ms

    coverage = signals.get("coverage")
    if isinstance(coverage, dict):
        coverage["signals_buy"] = sum(item.get("signal") == "BUY" for item in rows if isinstance(item, dict))
        coverage["signals_sell"] = sum(item.get("signal") == "SELL" for item in rows if isinstance(item, dict))
        coverage["signals_wait"] = sum(
            item.get("signal") == "WAIT" and item.get("signal_status") == "wait"
            for item in rows if isinstance(item, dict)
        )
        coverage["unavailable"] = sum(item.get("signal_status") == "unavailable" for item in rows if isinstance(item, dict))
        coverage["usable_symbols"] = sum(item.get("signal_status") in ("candidate", "wait") for item in rows if isinstance(item, dict))

    unavailable = sum(item.get("signal_status") == "unavailable" for item in rows if isinstance(item, dict))
    signals["status"] = "unavailable" if rows and unavailable == len(rows) else "partial" if unavailable else "complete"
    result["signal_status"] = signals["status"]
    if result.get("status") not in ("failed", "cancelled"):
        result["status"] = signals["status"]
    result["freshness"] = {
        "status": "expired" if expired_symbols else "fresh",
        "checked_at_ms": now_ms,
        "expired_symbols": expired_symbols,
    }
    return result


class ScanJobStore:
    """Thread-safe SQLite job store; safe for one application process/instance."""

    def __init__(self, database_path: str | None = None):
        configured = database_path or os.getenv("SCAN_JOB_DB_PATH", "data/scan_jobs.sqlite3")
        self.database_path = configured
        if configured != ":memory:":
            Path(configured).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._initialize()

    def _connect(self):
        connection = sqlite3.connect(self.database_path, timeout=10, isolation_level=None)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout=10000")
        connection.execute("PRAGMA foreign_keys=ON")
        return connection

    def check_ready(self) -> bool:
        """Check that the configured job store can execute a trivial read."""
        with self._connect() as db:
            row = db.execute("SELECT 1").fetchone()
            return row is not None and row[0] == 1

    def _initialize(self):
        with self._lock, self._connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("""
                CREATE TABLE IF NOT EXISTS scan_jobs (
                    scan_id TEXT PRIMARY KEY,
                    state TEXT NOT NULL CHECK(state IN ('queued','running','completed','failed','cancelled')),
                    request_key TEXT UNIQUE,
                    payload_json TEXT NOT NULL,
                    checkpoint_json TEXT NOT NULL,
                    progress_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    heartbeat_at_unix REAL,
                    started_at TEXT,
                    completed_at TEXT,
                    resume_count INTEGER NOT NULL DEFAULT 0,
                    error_code TEXT,
                    error_message TEXT
                )
            """)
            db.execute("CREATE INDEX IF NOT EXISTS idx_scan_jobs_state_created ON scan_jobs(state, created_at)")
            db.execute("CREATE INDEX IF NOT EXISTS idx_scan_jobs_created ON scan_jobs(created_at)")
            db.execute("""
                CREATE TABLE IF NOT EXISTS scan_job_candle_sections (
                    scan_id TEXT NOT NULL REFERENCES scan_jobs(scan_id) ON DELETE CASCADE,
                    symbol TEXT NOT NULL,
                    interval TEXT NOT NULL,
                    market_json TEXT NOT NULL,
                    section_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY(scan_id, symbol, interval)
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS provider_cooldowns (
                    provider TEXT PRIMARY KEY,
                    cooldown_until_ms INTEGER NOT NULL,
                    status_code INTEGER,
                    reason TEXT NOT NULL DEFAULT '',
                    updated_at TEXT NOT NULL
                )
            """)
            db.execute("CREATE TABLE IF NOT EXISTS scan_job_schema (version INTEGER NOT NULL)")
            row = db.execute("SELECT version FROM scan_job_schema LIMIT 1").fetchone()
            if row is None:
                db.execute("INSERT INTO scan_job_schema(version) VALUES (?)", (SCHEMA_VERSION,))
            elif row["version"] in (1, 2):
                db.execute("UPDATE scan_job_schema SET version=?", (SCHEMA_VERSION,))
            elif row["version"] != SCHEMA_VERSION:
                raise RuntimeError("Unsupported scan-job database schema version.")


    def get_provider_cooldown(self, provider: str, *, now_ms: int | None = None) -> dict | None:
        """Return an active persisted provider cooldown, pruning expired entries."""
        normalized = str(provider or "").strip().lower()
        if not normalized:
            raise ValueError("provider is required")
        now = int(time.time() * 1000) if now_ms is None else int(now_ms)
        with self._lock, self._connect() as db:
            row = db.execute(
                "SELECT provider, cooldown_until_ms, status_code, reason, updated_at "
                "FROM provider_cooldowns WHERE provider=?",
                (normalized,),
            ).fetchone()
            if row is None:
                return None
            if int(row["cooldown_until_ms"]) <= now:
                db.execute("DELETE FROM provider_cooldowns WHERE provider=?", (normalized,))
                return None
            return dict(row)

    def set_provider_cooldown(
        self, provider: str, cooldown_until_ms: int, status_code: int | None, reason: str
    ) -> None:
        normalized = str(provider or "").strip().lower()
        until_ms = int(cooldown_until_ms)
        if not normalized or until_ms <= 0:
            raise ValueError("provider and positive cooldown_until_ms are required")
        with self._lock, self._connect() as db:
            db.execute("""
                INSERT INTO provider_cooldowns(provider, cooldown_until_ms, status_code, reason, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(provider) DO UPDATE SET
                    cooldown_until_ms=CASE WHEN provider_cooldowns.cooldown_until_ms > excluded.cooldown_until_ms THEN provider_cooldowns.cooldown_until_ms ELSE excluded.cooldown_until_ms END,
                    status_code=excluded.status_code,
                    reason=excluded.reason,
                    updated_at=excluded.updated_at
            """, (normalized, until_ms, status_code, str(reason or "")[:500], utc_now()))

    def clear_provider_cooldown(self, provider: str) -> None:
        normalized = str(provider or "").strip().lower()
        if not normalized:
            raise ValueError("provider is required")
        with self._lock, self._connect() as db:
            db.execute("DELETE FROM provider_cooldowns WHERE provider=?", (normalized,))

    def create_or_get(self, payload: dict, request_key: str | None = None) -> tuple[dict, bool]:
        payload_json = _json_bytes(payload, MAX_PAYLOAD_BYTES)
        now = utc_now()
        scan_id = str(uuid.uuid4())
        initial = {"schema_version": 1, "current_stage": "queued", "updated_at": now}
        checkpoint_json = _json_bytes(initial, MAX_CHECKPOINT_BYTES)
        progress_json = _json_bytes({"stage": "queued", "completed": 0, "total": 1}, 4096)
        with self._lock, self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                if request_key:
                    existing = db.execute("SELECT * FROM scan_jobs WHERE request_key=?", (request_key,)).fetchone()
                    if existing:
                        db.execute("COMMIT")
                        return self._public(existing), False
                active = db.execute(
                    "SELECT * FROM scan_jobs WHERE state IN ('queued','running') ORDER BY created_at LIMIT 1"
                ).fetchone()
                if active:
                    db.execute("ROLLBACK")
                    raise ActiveScanExists(self._public(active))
                db.execute("""
                    INSERT INTO scan_jobs(scan_id,state,request_key,payload_json,checkpoint_json,progress_json,created_at,updated_at)
                    VALUES(?,?,?,?,?,?,?,?)
                """, (scan_id, "queued", request_key, payload_json, checkpoint_json, progress_json, now, now))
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
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM scan_jobs WHERE state='queued' ORDER BY created_at LIMIT 1").fetchone()
            if row is None:
                db.execute("COMMIT")
                return None
            changed = db.execute("""
                UPDATE scan_jobs SET state='running', started_at=COALESCE(started_at,?),
                    heartbeat_at_unix=?, updated_at=?, progress_json=?
                WHERE scan_id=? AND state='queued'
            """, (now, time.time(), now, _json_bytes({"stage":"starting","completed":0,"total":1},4096), row["scan_id"])).rowcount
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

    def heartbeat(self, scan_id: str, stage: str = "analysis"):
        """Refresh worker liveness without overwriting scanner-reported progress."""
        now = utc_now()
        with self._lock, self._connect() as db:
            return db.execute("""
                UPDATE scan_jobs SET heartbeat_at_unix=?, updated_at=?
                WHERE scan_id=? AND state='running'
            """, (time.time(), now, scan_id)).rowcount == 1

    def checkpoint(self, scan_id: str, checkpoint: dict, progress: dict | None = None):
        if not isinstance(checkpoint, dict) or checkpoint.get("schema_version") != 1:
            raise ValueError("Checkpoint must use schema_version 1.")
        checkpoint = deepcopy(checkpoint)
        checkpoint["updated_at"] = utc_now()
        progress_json = _json_bytes(progress or {}, 4096)
        with self._lock, self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                futures_scan = checkpoint.get("futures_scan")
                if isinstance(futures_scan, dict):
                    results_by_symbol_delta = futures_scan.pop("results_by_symbol_delta", None)
                    if isinstance(results_by_symbol_delta, dict):
                        _upsert_futures_candle_sections(db, scan_id, results_by_symbol_delta)
                    # Backward compatibility for full-map checkpoints produced
                    # before the delta format was introduced.
                    results_by_symbol = futures_scan.pop("results_by_symbol", None)
                    if isinstance(results_by_symbol, dict):
                        _upsert_futures_candle_sections(db, scan_id, results_by_symbol)
                encoded = _json_bytes(checkpoint, MAX_CHECKPOINT_BYTES)
                changed = db.execute("""
                    UPDATE scan_jobs SET checkpoint_json=?, progress_json=?, heartbeat_at_unix=?, updated_at=?
                    WHERE scan_id=? AND state='running'
                """, (encoded, progress_json, time.time(), utc_now(), scan_id)).rowcount
                if changed != 1:
                    db.execute("ROLLBACK")
                    return False
                db.execute("COMMIT")
                return True
            except Exception:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                raise

    def finish(self, scan_id: str, report: dict):
        stored_report = deepcopy(report)
        normalized_candles = (
            isinstance(stored_report, dict)
            and stored_report.get("scanner_type") == "binance_usdm_futures"
            and isinstance(stored_report.get("scan"), dict)
            and isinstance(stored_report["scan"].get("results"), list)
        )
        if normalized_candles:
            for market in stored_report["scan"]["results"]:
                if isinstance(market, dict):
                    market.pop("candles", None)
        checkpoint = {
            "schema_version": 1,
            "current_stage": "completed",
            "result": stored_report,
            "futures_candles_normalized": bool(normalized_candles),
        }
        encoded = _json_bytes(checkpoint, MAX_CHECKPOINT_BYTES)
        now = utc_now()
        with self._lock, self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                if normalized_candles:
                    db.execute("DELETE FROM scan_job_candle_sections WHERE scan_id=?", (scan_id,))
                    _upsert_futures_candle_sections(db, scan_id, report["scan"]["results"])
                changed = db.execute("""
                    UPDATE scan_jobs SET state='completed', checkpoint_json=?, progress_json=?,
                        completed_at=?, updated_at=?, heartbeat_at_unix=NULL
                    WHERE scan_id=? AND state='running'
                """, (encoded, _json_bytes({"stage":"completed","completed":1,"total":1},4096), now, now, scan_id)).rowcount
                if changed:
                    _prune_terminal_jobs(db)
                else:
                    db.execute("ROLLBACK")
                    return False
                db.execute("COMMIT")
                return True
            except Exception:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                raise

    def fail(self, scan_id: str, code: str, message: str):
        now = utc_now()
        safe_message = str(message)[:500]
        with self._lock, self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            changed = db.execute("""
                UPDATE scan_jobs SET state='failed', error_code=?, error_message=?,
                    completed_at=?, updated_at=?, heartbeat_at_unix=NULL
                WHERE scan_id=? AND state='running'
            """, (str(code)[:80], safe_message, now, now, scan_id)).rowcount
            if changed:
                _prune_terminal_jobs(db)
            db.execute("COMMIT")
            return changed == 1

    def recover_stale(self, stale_after: int = STALE_AFTER_SECONDS) -> dict:
        now_epoch = time.time()
        recovered = failed = 0
        with self._lock, self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            rows = db.execute("SELECT * FROM scan_jobs WHERE state='running'").fetchall()
            for row in rows:
                heartbeat = row["heartbeat_at_unix"]
                if heartbeat is not None and now_epoch - heartbeat <= stale_after:
                    continue
                checkpoint = _decode(row["checkpoint_json"], None)
                valid = (
                    isinstance(checkpoint, dict)
                    and checkpoint.get("schema_version") == 1
                    and isinstance(checkpoint.get("current_stage"), str)
                )
                if valid and row["resume_count"] < MAX_RESUMES:
                    changed = db.execute("""
                        UPDATE scan_jobs SET state='queued', resume_count=resume_count+1,
                            updated_at=?, heartbeat_at_unix=NULL,
                            progress_json=?
                        WHERE scan_id=? AND state='running' AND heartbeat_at_unix IS ?
                    """, (utc_now(), _json_bytes({"stage":"requeued_after_restart","completed":0,"total":1},4096),
                          row["scan_id"], heartbeat)).rowcount
                    recovered += changed
                else:
                    db.execute("""
                        UPDATE scan_jobs SET state='failed', error_code='interrupted_no_resume',
                            error_message='Interrupted scan could not be safely requeued.',
                            completed_at=?, updated_at=?, heartbeat_at_unix=NULL
                        WHERE scan_id=? AND state='running'
                    """, (utc_now(), utc_now(), row["scan_id"]))
                    failed += 1
            if failed:
                _prune_terminal_jobs(db)
            db.execute("COMMIT")
        return {"requeued": recovered, "failed": failed}

    def get(self, scan_id: str, *, now_ms: int | None = None) -> dict | None:
        with self._lock, self._connect() as db:
            row = db.execute("SELECT * FROM scan_jobs WHERE scan_id=?", (scan_id,)).fetchone()
            return self._public(row, now_ms=now_ms) if row else None

    def latest(self, *, now_ms: int | None = None) -> dict | None:
        with self._lock, self._connect() as db:
            row = db.execute("SELECT * FROM scan_jobs ORDER BY created_at DESC LIMIT 1").fetchone()
            return self._public(row, now_ms=now_ms) if row else None

    def get_result(self, scan_id: str, *, now_ms: int | None = None) -> dict | None:
        with self._lock, self._connect() as db:
            row = db.execute(
                "SELECT state, payload_json, checkpoint_json FROM scan_jobs WHERE scan_id=?",
                (scan_id,),
            ).fetchone()
            if row is None or row["state"] != "completed":
                return None
            checkpoint = _decode(row["checkpoint_json"], {})
            result = checkpoint.get("result") if isinstance(checkpoint, dict) else None
            if not isinstance(result, dict):
                return None
            if checkpoint.get("futures_candles_normalized") is True:
                result = _restore_futures_result_candles(db, scan_id, result)
            payload = _decode(row["payload_json"], {})
            if isinstance(payload, dict) and payload.get("scanner_type") == "binance_usdm_futures":
                result = _expire_futures_result(result, now_ms=now_ms)
            return result

    def _public(self, row, include_payload: bool = False, *, now_ms: int | None = None) -> dict:
        if row is None:
            return None
        checkpoint = _decode(row["checkpoint_json"], {})
        payload = _decode(row["payload_json"], {})
        result = checkpoint.get("result") if isinstance(checkpoint, dict) else None
        if isinstance(payload, dict) and payload.get("scanner_type") == "binance_usdm_futures" and isinstance(result, dict):
            result = _expire_futures_result(result, now_ms=now_ms)
        result_summary = None
        if isinstance(result, dict):
            signals = result.get("signals") if isinstance(result.get("signals"), dict) else None
            signal_coverage = signals.get("coverage") if isinstance(signals, dict) and isinstance(signals.get("coverage"), dict) else {}
            if signals is not None:
                buy_count = int(signal_coverage.get("signals_buy", 0) or 0)
                sell_count = int(signal_coverage.get("signals_sell", 0) or 0)
                result_summary = {
                    "status": result.get("status"),
                    "generated_at": result.get("generated_at"),
                    "decision": signals.get("ruleset_version"),
                    "candidate_count": buy_count + sell_count,
                    "buy_count": buy_count,
                    "sell_count": sell_count,
                    "wait_count": int(signal_coverage.get("signals_wait", 0) or 0),
                    "unavailable_count": int(signal_coverage.get("unavailable", 0) or 0),
                    "scan_status": result.get("scan_status"),
                    "signal_status": result.get("signal_status"),
                }
            else:
                result_summary = {
                    "status": result.get("status"),
                    "generated_at": result.get("generated_at"),
                    "decision": result.get("decision"),
                    "candidate_count": (result.get("source_scan") or {}).get("candidate_count"),
                }
        output = {
            "scan_id": row["scan_id"],
            "scanner_type": payload.get("scanner_type", "spot") if isinstance(payload, dict) else "spot",
            "state": row["state"],
            "created_at": row["created_at"], "updated_at": row["updated_at"],
            "started_at": row["started_at"], "completed_at": row["completed_at"],
            "resume_count": row["resume_count"], "progress": _decode(row["progress_json"], {}),
            "result_summary": result_summary, "error_code": row["error_code"],
            "error": row["error_message"],
        }
        if include_payload:
            output["payload"] = _decode(row["payload_json"], {})
            output["checkpoint"] = checkpoint
        return output


class ActiveScanExists(RuntimeError):
    def __init__(self, active_job: dict):
        super().__init__("A scan is already queued or running.")
        self.active_job = active_job


class ScanJobWorker:
    """One worker thread per process; the configured store coordinates claims across instances when supported."""

    def __init__(
        self,
        store: ScanJobStore,
        runner: Callable[[dict, dict, Callable], dict],
        *,
        recovery_interval_seconds: float = 5.0,
        stale_after_seconds: int = STALE_AFTER_SECONDS,
        base_error_backoff_seconds: float = 0.5,
        max_error_backoff_seconds: float = 30.0,
    ):
        self.store = store
        self.runner = runner
        self.recovery_interval_seconds = max(0.01, float(recovery_interval_seconds))
        self.stale_after_seconds = max(0, int(stale_after_seconds))
        self.base_error_backoff_seconds = max(0.01, float(base_error_backoff_seconds))
        self.max_error_backoff_seconds = max(self.base_error_backoff_seconds, float(max_error_backoff_seconds))
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        try:
            self.store.recover_stale(stale_after=self.stale_after_seconds)
        except Exception:
            _LOGGER.exception("Initial stale scan-job recovery failed; worker will retry in its loop.")
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="durable-scan-worker", daemon=True)
        self._thread.start()

    def notify(self):
        self._wake.set()

    def stop(self, timeout: float = 2.0):
        self._stop.set()
        self._wake.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=max(0.0, timeout))

    def _loop(self):
        last_recovery = time.monotonic()
        consecutive_store_errors = 0
        while not self._stop.is_set():
            try:
                if time.monotonic() - last_recovery >= self.recovery_interval_seconds:
                    self.store.recover_stale(stale_after=self.stale_after_seconds)
                    last_recovery = time.monotonic()
                job = self.store.claim_next()
                consecutive_store_errors = 0
            except Exception:
                consecutive_store_errors += 1
                backoff = min(
                    self.max_error_backoff_seconds,
                    self.base_error_backoff_seconds * (2 ** min(consecutive_store_errors - 1, 10)),
                )
                _LOGGER.exception(
                    "Scan-job store recovery/claim failed; worker will retry (attempt=%s, backoff=%.2fs).",
                    consecutive_store_errors,
                    backoff,
                )
                self._wake.wait(backoff)
                self._wake.clear()
                continue

            if job is None:
                self._wake.wait(1.0)
                self._wake.clear()
                continue
            scan_id = job["scan_id"]
            heartbeat_stop = threading.Event()

            def heartbeat_loop():
                while not heartbeat_stop.wait(HEARTBEAT_SECONDS):
                    try:
                        if not self.store.heartbeat(scan_id):
                            return
                    except Exception:
                        _LOGGER.exception("Heartbeat failed for scan job %s; will retry.", scan_id)

            heartbeat_thread = threading.Thread(target=heartbeat_loop, daemon=True)
            heartbeat_thread.start()
            try:
                checkpoint = job.get("checkpoint") or {"schema_version": 1, "current_stage": "queued"}
                if checkpoint.get("current_stage") == "queued":
                    checkpoint = {"schema_version": 1, "current_stage": "scan_discovery"}
                    self.store.checkpoint(scan_id, checkpoint, {"stage":"scan_discovery","completed":0,"total":1})
                checkpoint = {**checkpoint, "scan_id": scan_id}
                def save_checkpoint(updated, progress):
                    if not self.store.checkpoint(scan_id, updated, progress):
                        raise RuntimeError("Scan job stopped accepting checkpoints.")
                report = self.runner(job.get("payload") or {}, checkpoint, save_checkpoint)
                if not isinstance(report, dict):
                    raise ValueError("Scanner returned an invalid report.")
                if not self.store.finish(scan_id, report):
                    raise RuntimeError("Scan job state changed before completion could be committed.")
            except Exception as exc:
                _LOGGER.exception(
                    "Scan job %s failed (error_code=%s): %s",
                    scan_id,
                    type(exc).__name__,
                    exc,
                )
                try:
                    self.store.fail(scan_id, type(exc).__name__, str(exc))
                except Exception:
                    _LOGGER.exception("Failed to mark scan job %s as failed after runner error.", scan_id)
            finally:
                heartbeat_stop.set()
                heartbeat_thread.join(timeout=1.0)

def create_scan_job_store():
    """Build the explicitly configured scan-job backend; never silently fall back."""
    backend = os.getenv("SCAN_JOB_STORAGE", "sqlite").strip().lower()
    if backend == "sqlite":
        return ScanJobStore()
    if backend == "postgres":
        from app.postgres_scan_jobs import PostgresScanJobStore
        return PostgresScanJobStore()
    raise RuntimeError("SCAN_JOB_STORAGE must be either 'sqlite' or 'postgres'.")
