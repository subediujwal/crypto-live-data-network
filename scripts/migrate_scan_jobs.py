"""Apply versioned PostgreSQL scan-job migrations safely.

Usage: DATABASE_URL='postgresql://...' python -m scripts.migrate_scan_jobs
The DSN is never printed. Each migration and its checksum record commit atomically.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import sys
from urllib.parse import parse_qs, urlparse

MIGRATIONS_DIR = Path(__file__).resolve().parents[1] / "migrations" / "postgres"
MIGRATION_LOCK_ID = 7_318_420_261


def _migration_files() -> list[Path]:
    return sorted(MIGRATIONS_DIR.glob("[0-9][0-9][0-9]_*.sql"))


def _checksum(sql: str) -> str:
    return hashlib.sha256(sql.encode("utf-8")).hexdigest()


def _validate_dsn(dsn: str) -> None:
    """Reject malformed DSNs and remote migration connections without TLS."""
    parsed = urlparse((dsn or "").strip())
    if parsed.scheme not in {"postgres", "postgresql"} or not parsed.hostname:
        raise ValueError("DATABASE_URL must be a PostgreSQL connection URL.")
    if parsed.hostname not in {"localhost", "127.0.0.1", "::1"}:
        ssl_modes = parse_qs(parsed.query).get("sslmode", [])
        if not ssl_modes or ssl_modes[-1].lower() not in {"require", "verify-ca", "verify-full"}:
            raise ValueError("Remote PostgreSQL migration connections must explicitly require TLS.")


def apply_migrations(dsn: str) -> list[int]:
    _validate_dsn(dsn)
    try:
        import psycopg
    except ImportError as exc:  # pragma: no cover - depends on optional extra
        raise RuntimeError(
            "PostgreSQL migrations require the optional 'postgres' dependency."
        ) from exc

    applied_now: list[int] = []
    with psycopg.connect(dsn, connect_timeout=5) as connection:
        # Transaction-scoped lock serializes migration runners across instances.
        connection.execute("SELECT pg_advisory_xact_lock(%s)", (MIGRATION_LOCK_ID,))
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS scan_job_migrations (
                version INTEGER PRIMARY KEY,
                checksum TEXT NOT NULL,
                applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
            """
        )
        for path in _migration_files():
            version = int(path.name.split("_", 1)[0])
            sql = path.read_text(encoding="utf-8")
            checksum = _checksum(sql)
            existing = connection.execute(
                "SELECT checksum FROM scan_job_migrations WHERE version = %s",
                (version,),
            ).fetchone()
            if existing is not None:
                if existing[0] != checksum:
                    raise RuntimeError(
                        f"PostgreSQL migration {version} checksum mismatch; refusing to continue."
                    )
                continue

            # DDL and its ledger record are in the same transaction. A failed
            # migration rolls back, allowing a corrected migration to be retried.
            connection.execute(sql)
            connection.execute(
                "INSERT INTO scan_job_migrations(version, checksum) VALUES (%s, %s)",
                (version, checksum),
            )
            applied_now.append(version)
    return applied_now


def main() -> int:
    dsn = os.environ.get("DATABASE_URL", "").strip()
    if not dsn:
        print("DATABASE_URL is required; no migration was attempted.", file=sys.stderr)
        return 2
    try:
        versions = apply_migrations(dsn)
    except Exception as exc:
        # Driver exceptions can include connection metadata; intentionally emit
        # only the exception class, never the DSN or raw driver message.
        print(
            f"PostgreSQL scan-job migration failed ({type(exc).__name__}).",
            file=sys.stderr,
        )
        return 1
    print(f"PostgreSQL scan-job migrations applied: {versions or 'none (up to date)'}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
