"""SQLite persistence for four-hour research signals.

SQLite is local-file storage. The caller must explicitly mark the configured path
persistent only when it is backed by durable storage.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from app.analysis.signals import summarize_signal_performance


class SignalStore:
    def __init__(self, db_path: str | Path, *, storage_mode: str = "ephemeral"):
        self.db_path = Path(db_path)
        self.storage_mode = storage_mode if storage_mode in ("persistent", "ephemeral") else "ephemeral"
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self):
        connection = sqlite3.connect(str(self.db_path), timeout=10)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self):
        with self._connect() as connection:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.execute("""
                CREATE TABLE IF NOT EXISTS signals (
                    signal_id TEXT PRIMARY KEY,
                    symbol TEXT NOT NULL,
                    direction TEXT NOT NULL,
                    status TEXT NOT NULL,
                    outcome_status TEXT NOT NULL,
                    generated_at TEXT NOT NULL,
                    expires_at TEXT NOT NULL,
                    confidence_score INTEGER NOT NULL,
                    payload_json TEXT NOT NULL,
                    outcome_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)
            connection.execute("CREATE INDEX IF NOT EXISTS idx_signals_generated_at ON signals(generated_at DESC)")
            connection.execute("CREATE INDEX IF NOT EXISTS idx_signals_symbol ON signals(symbol, generated_at DESC)")
            connection.execute("CREATE INDEX IF NOT EXISTS idx_signals_active ON signals(status, outcome_status)")
            connection.execute("""
                CREATE TABLE IF NOT EXISTS scan_runs (
                    run_id TEXT PRIMARY KEY,
                    generated_at TEXT NOT NULL,
                    status TEXT NOT NULL,
                    summary_json TEXT NOT NULL
                )
            """)

    def insert_signal(self, signal: dict) -> bool:
        outcome = signal.get("outcome") or {"status": "pending"}
        with self._connect() as connection:
            cursor = connection.execute("""
                INSERT OR IGNORE INTO signals (
                    signal_id, symbol, direction, status, outcome_status,
                    generated_at, expires_at, confidence_score,
                    payload_json, outcome_json, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                signal["signal_id"], signal.get("symbol", ""), signal.get("direction", "neutral"),
                signal.get("status", "neutral"), outcome.get("status", "pending"),
                signal["generated_at"], signal["expires_at"], int(signal.get("confidence_score", 0)),
                json.dumps(signal, separators=(",", ":"), sort_keys=True),
                json.dumps(outcome, separators=(",", ":"), sort_keys=True),
                datetime.now(timezone.utc).isoformat(),
            ))
            return cursor.rowcount == 1

    def update_outcome(self, signal_id: str, outcome: dict) -> bool:
        with self._connect() as connection:
            row = connection.execute("SELECT payload_json FROM signals WHERE signal_id=?", (signal_id,)).fetchone()
            if row is None:
                return False
            payload = json.loads(row["payload_json"])
            payload["outcome"] = outcome
            cursor = connection.execute("""
                UPDATE signals SET outcome_status=?, outcome_json=?, payload_json=?, updated_at=?
                WHERE signal_id=?
            """, (
                outcome.get("status", "pending"),
                json.dumps(outcome, separators=(",", ":"), sort_keys=True),
                json.dumps(payload, separators=(",", ":"), sort_keys=True),
                datetime.now(timezone.utc).isoformat(),
                signal_id,
            ))
            return cursor.rowcount == 1

    def get_signal(self, signal_id: str):
        with self._connect() as connection:
            row = connection.execute("SELECT payload_json FROM signals WHERE signal_id=?", (signal_id,)).fetchone()
        return json.loads(row["payload_json"]) if row else None

    def list_signals(self, *, symbol: str | None = None, status: str | None = None, limit: int = 100, offset: int = 0):
        if not 1 <= limit <= 500 or offset < 0:
            raise ValueError("limit must be 1–500 and offset must be non-negative")
        clauses, params = [], []
        if symbol:
            clauses.append("symbol=?")
            params.append(symbol.upper())
        if status:
            clauses.append("status=?")
            params.append(status)
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        params.extend([limit, offset])
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT payload_json FROM signals" + where + " ORDER BY generated_at DESC LIMIT ? OFFSET ?",
                params,
            ).fetchall()
        return [json.loads(row["payload_json"]) for row in rows]

    def list_active_signals(self, *, limit: int = 200):
        with self._connect() as connection:
            rows = connection.execute("""
                SELECT payload_json FROM signals
                WHERE status='active' AND outcome_status IN ('pending', 'awaiting_entry')
                ORDER BY generated_at ASC LIMIT ?
            """, (limit,)).fetchall()
        return [json.loads(row["payload_json"]) for row in rows]

    def record_scan_run(self, run_id: str, generated_at: str, status: str, summary: dict):
        with self._connect() as connection:
            connection.execute("""
                INSERT OR REPLACE INTO scan_runs(run_id, generated_at, status, summary_json)
                VALUES (?, ?, ?, ?)
            """, (run_id, generated_at, status, json.dumps(summary, separators=(",", ":"), sort_keys=True)))

    def list_scan_runs(self, *, limit: int = 30):
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT run_id, generated_at, status, summary_json FROM scan_runs ORDER BY generated_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [{
            "run_id": row["run_id"], "generated_at": row["generated_at"],
            "status": row["status"], "summary": json.loads(row["summary_json"]),
        } for row in rows]

    def performance_summary(self):
        with self._connect() as connection:
            rows = connection.execute("SELECT payload_json FROM signals ORDER BY generated_at DESC").fetchall()
        signals = [json.loads(row["payload_json"]) for row in rows]
        return {
            **summarize_signal_performance(signals),
            "storage_mode": self.storage_mode,
            "durable": self.storage_mode == "persistent",
            "warning": None if self.storage_mode == "persistent" else "Local SQLite storage may be lost on Render restart/redeploy unless SIGNAL_DB_PATH is on a persistent mounted volume.",
        }

    def health(self):
        with self._connect() as connection:
            signal_count = connection.execute("SELECT COUNT(*) FROM signals").fetchone()[0]
            run_count = connection.execute("SELECT COUNT(*) FROM scan_runs").fetchone()[0]
        return {
            "status": "available",
            "storage": "sqlite",
            "storage_mode": self.storage_mode,
            "durable": self.storage_mode == "persistent",
            "signal_count": signal_count,
            "scan_run_count": run_count,
            "warning": None if self.storage_mode == "persistent" else "SQLite is local-file storage and may be lost on ephemeral service restart.",
        }
