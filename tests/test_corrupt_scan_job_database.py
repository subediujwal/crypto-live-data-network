import sqlite3
from pathlib import Path

import pytest
from fastapi import HTTPException, Response

import app.main as main


def test_corrupt_scan_database_is_quarantined_and_startup_fails_scanner_closed(tmp_path, monkeypatch):
    database = tmp_path / "scan_jobs.sqlite3"
    corrupt_bytes = b"this is not a SQLite database"
    database.write_bytes(corrupt_bytes)

    monkeypatch.setenv("SCAN_JOB_STORAGE", "sqlite")
    monkeypatch.setenv("SCAN_JOB_DB_PATH", str(database))
    monkeypatch.setattr(main, "_scan_job_store", None)
    monkeypatch.setattr(main, "_scan_job_worker", None)
    monkeypatch.setattr(main, "_scan_job_store_error", None)

    store, worker = main._ensure_scan_job_worker()

    assert store is not None
    assert worker is None
    assert main._scan_job_store_error == "corrupt_database_quarantined"
    assert database.exists()
    with sqlite3.connect(database) as connection:
        assert connection.execute("SELECT version FROM scan_job_schema").fetchone()[0] == 3

    quarantined = [
        path for path in tmp_path.glob("scan_jobs.sqlite3.corrupt-*")
        if not path.name.endswith(("-wal", "-shm"))
    ]
    assert len(quarantined) == 1
    assert quarantined[0].read_bytes() == corrupt_bytes

    # The startup hook is safe to call again and does not start the worker.
    main.start_durable_scan_worker()
    assert main._scan_job_worker is None
    with pytest.raises(HTTPException) as error:
        main._require_scan_job_store()
    assert error.value.status_code == 503
    assert error.value.detail["status"] == "scan_storage_unavailable"
    with pytest.raises(HTTPException) as readiness_error:
        main.readiness()
    assert readiness_error.value.status_code == 503


def test_corrupt_scan_database_prevents_binance_research_upstream_call(tmp_path, monkeypatch):
    database = tmp_path / "scan_jobs.sqlite3"
    database.write_bytes(b"corrupt")
    monkeypatch.setenv("SCAN_JOB_DB_PATH", str(database))
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    original_getenv = main.os.getenv
    monkeypatch.setattr(main.os, "getenv", lambda name, default=None: "private" if name == "APP_ACCESS_MODE" else original_getenv(name, default))
    monkeypatch.setattr(main, "_scan_job_store", None)
    monkeypatch.setattr(main, "_scan_job_worker", None)
    monkeypatch.setattr(main, "_scan_job_store_error", None)
    monkeypatch.setattr(main, "_futures_job_results_enabled", lambda: True)

    calls = []
    class Adapter:
        def get_research(self, *args, **kwargs):
            calls.append((args, kwargs))
            return {"symbol": "BTCUSDT"}

    monkeypatch.setattr(main, "binance_futures_research_adapter", Adapter())
    with pytest.raises(HTTPException) as error:
        main.get_binance_futures_research("BTCUSDT", Response(), interval="1h", limit=100)

    assert error.value.status_code == 503
    assert calls == []


def test_postgres_database_errors_are_not_quarantined_as_sqlite(tmp_path, monkeypatch):
    import app.main as main

    database = tmp_path / "not-a-sqlite-file"
    database.write_bytes(b"not a SQLite database")
    monkeypatch.setenv("SCAN_JOB_STORAGE", "postgres")
    monkeypatch.setenv("SCAN_JOB_DB_PATH", str(database))
    monkeypatch.setattr(main, "_scan_job_store", None)
    monkeypatch.setattr(main, "_scan_job_worker", None)
    monkeypatch.setattr(main, "_scan_job_store_error", None)

    def fail_postgres_store():
        raise sqlite3.DatabaseError("simulated driver-level failure")

    monkeypatch.setattr(main, "create_scan_job_store", fail_postgres_store)
    with pytest.raises(sqlite3.DatabaseError):
        main._ensure_scan_job_worker()

    assert database.read_bytes() == b"not a SQLite database"
    assert list(tmp_path.glob("not-a-sqlite-file.corrupt-*")) == []
    assert main._scan_job_store_error is None


def test_corrupt_sqlite_wal_and_shm_sidecars_are_quarantined_together(tmp_path, monkeypatch):
    database = tmp_path / "scan_jobs.sqlite3"
    database.write_bytes(b"corrupt sqlite database")
    wal = tmp_path / "scan_jobs.sqlite3-wal"
    shm = tmp_path / "scan_jobs.sqlite3-shm"
    wal.write_bytes(b"wal sidecar")
    shm.write_bytes(b"shm sidecar")
    monkeypatch.setenv("SCAN_JOB_STORAGE", "sqlite")
    monkeypatch.setenv("SCAN_JOB_DB_PATH", str(database))
    monkeypatch.setattr(main, "_scan_job_store", None)
    monkeypatch.setattr(main, "_scan_job_worker", None)
    monkeypatch.setattr(main, "_scan_job_store_error", None)

    store, worker = main._ensure_scan_job_worker()

    assert store is not None
    assert worker is None
    quarantined = [
        path for path in tmp_path.glob("scan_jobs.sqlite3.corrupt-*")
        if not path.name.endswith(("-wal", "-shm"))
    ]
    assert len(quarantined) == 1
    assert quarantined[0].read_bytes() == b"corrupt sqlite database"
    # SQLite may touch sidecars while discovering the corruption; preserve
    # the evidence files, but do not assume their pre-open bytes are unchanged.
    assert Path(f"{quarantined[0]}-wal").is_file()
    assert Path(f"{quarantined[0]}-shm").is_file()


def test_corrupt_scan_database_blocks_cooldown_status_and_spot_backtest_upstream_call(tmp_path, monkeypatch):
    database = tmp_path / "scan_jobs.sqlite3"
    database.write_bytes(b"corrupt")
    monkeypatch.setenv("SCAN_JOB_STORAGE", "sqlite")
    monkeypatch.setenv("SCAN_JOB_DB_PATH", str(database))
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setattr(main, "_scan_job_store", None)
    monkeypatch.setattr(main, "_scan_job_worker", None)
    monkeypatch.setattr(main, "_scan_job_store_error", None)

    with pytest.raises(HTTPException) as cooldown_error:
        main.get_scanner_provider_cooldown(Response())
    assert cooldown_error.value.status_code == 503
    assert cooldown_error.value.detail["status"] == "scan_storage_unavailable"

    # Reset the module-level recovery state and use a separate corrupt DB for
    # the direct Spot backtest route; it must not contact Binance without
    # persistent cooldown storage.
    second_database = tmp_path / "second_scan_jobs.sqlite3"
    second_database.write_bytes(b"corrupt")
    monkeypatch.setenv("SCAN_JOB_DB_PATH", str(second_database))
    monkeypatch.setattr(main, "_scan_job_store", None)
    monkeypatch.setattr(main, "_scan_job_worker", None)
    monkeypatch.setattr(main, "_scan_job_store_error", None)
    monkeypatch.setattr(main, "BINANCE_DATA_ACCESS_ENABLED", True)
    monkeypatch.setattr(main, "UNIVERSE_SCAN_BINANCE_ENABLED", True)

    calls = []
    class Adapter:
        def get_server_time_ms(self, **kwargs):
            calls.append(("server_time", kwargs))
            return 1_800_000_000_000

        def get_klines(self, *args, **kwargs):
            calls.append(("klines", args, kwargs))
            return {"candles": []}

    monkeypatch.setattr(main, "binance_adapter", Adapter())
    with pytest.raises(HTTPException) as backtest_error:
        main.get_scanner_backtest("ETHUSDT")
    assert backtest_error.value.status_code == 503
    assert calls == []


def test_non_corruption_sqlite_io_error_does_not_quarantine_database(tmp_path, monkeypatch):
    database = tmp_path / "scan_jobs.sqlite3"
    original_bytes = b"preserve a valid database file on I/O errors"
    database.write_bytes(original_bytes)
    monkeypatch.setenv("SCAN_JOB_STORAGE", "sqlite")
    monkeypatch.setenv("SCAN_JOB_DB_PATH", str(database))
    monkeypatch.setattr(main, "_scan_job_store", None)
    monkeypatch.setattr(main, "_scan_job_worker", None)
    monkeypatch.setattr(main, "_scan_job_store_error", None)

    def fail_with_io_error():
        raise sqlite3.OperationalError("disk I/O error")

    monkeypatch.setattr(main, "create_scan_job_store", fail_with_io_error)
    with pytest.raises(sqlite3.OperationalError, match="disk I/O error"):
        main._ensure_scan_job_worker()

    assert database.read_bytes() == original_bytes
    assert list(tmp_path.glob("scan_jobs.sqlite3.corrupt-*")) == []
    assert main._scan_job_store_error is None
