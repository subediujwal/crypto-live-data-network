"""Safety checks for the standalone PostgreSQL migration entry point."""
import pytest

from scripts.migrate_scan_jobs import _validate_dsn


@pytest.mark.parametrize(
    "dsn",
    [
        "",
        "sqlite:///tmp/scan_jobs.db",
        "postgresql://db.example.com/scan_jobs",
        "postgresql://db.example.com/scan_jobs?sslmode=disable",
        "postgresql://db.example.com/scan_jobs?sslmode=prefer",
    ],
)
def test_migration_rejects_invalid_or_unencrypted_remote_dsn(dsn):
    with pytest.raises(ValueError):
        _validate_dsn(dsn)


@pytest.mark.parametrize(
    "dsn",
    [
        "postgresql://postgres:postgres@localhost:5432/scan_jobs",
        "postgresql://user:secret@db.example.com/scan_jobs?sslmode=require",
        "postgresql://user:secret@db.example.com/scan_jobs?sslmode=verify-ca",
        "postgresql://user:secret@db.example.com/scan_jobs?sslmode=verify-full",
    ],
)
def test_migration_accepts_local_ci_and_tls_protected_remote_dsn(dsn):
    _validate_dsn(dsn)
