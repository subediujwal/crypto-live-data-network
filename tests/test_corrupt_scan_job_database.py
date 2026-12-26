import sqlite3

import pytest
from fastapi import HTTPException, Response

import app.main as main


def test_corrupt_scan_database_is_quarantined_and_startup_fails_scanner_closed(tmp_path, monkeypatch):
    database = tmp_path / "scan_jobs.sqlite3"
    corrupt_bytes = b"this is not a SQLite database"
    database.write_bytes(corrupt_bytes)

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

    quarantined = list(tmp_path.glob("scan_jobs.sqlite3.corrupt-*"))
    assert len(quarantined) == 1
    assert quarantined[0].read_bytes() == corrupt_bytes

    # The startup hook is safe to call again and does not start the worker.
    main.start_durable_scan_worker()
    assert main._scan_job_worker is None
    with pytest.raises(HTTPException) as error:
        main._require_scan_job_store()
    assert error.value.status_code == 503
    assert error.value.detail["status"] == "scan_storage_unavailable"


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
