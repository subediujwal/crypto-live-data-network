"""Unit tests for PostgreSQL connection failure and pool recovery paths.

These tests use a mocked psycopg boundary and do not require a database. Real
transaction/concurrency behavior remains covered by test_postgres_scan_jobs.py.
"""
from __future__ import annotations

import sys
import threading
from types import SimpleNamespace

import pytest

from app.postgres_scan_jobs import PostgresScanJobStore


def _store_with_pool(size=1):
    store = PostgresScanJobStore.__new__(PostgresScanJobStore)
    store.database_url = "postgresql://test.invalid/example?sslmode=require"
    store._connections = threading.BoundedSemaphore(size)
    store._lock = threading.RLock()
    return store


def test_connection_failure_releases_pool_slot_and_propagates(monkeypatch):
    store = _store_with_pool(size=1)
    attempts = []

    def connect(*args, **kwargs):
        attempts.append((args, kwargs))
        raise OSError("database temporarily unavailable")

    monkeypatch.setitem(sys.modules, "psycopg", SimpleNamespace(connect=connect))

    with pytest.raises(OSError, match="temporarily unavailable"):
        store._connect()

    # A failed socket/connect attempt must not permanently consume capacity.
    assert store._connections.acquire(blocking=False) is True
    store._connections.release()
    assert len(attempts) == 1
    assert attempts[0][1]["connect_timeout"] == 5


def test_connection_pool_exhaustion_fails_fast_without_fallback(monkeypatch):
    store = _store_with_pool(size=1)
    assert store._connections.acquire(blocking=False) is True

    class ExhaustedPool:
        def acquire(self, timeout):
            assert timeout == 5
            return False

    store._connections = ExhaustedPool()
    monkeypatch.setitem(
        sys.modules,
        "psycopg",
        SimpleNamespace(connect=lambda *args, **kwargs: pytest.fail("must not connect")),
    )

    with pytest.raises(RuntimeError, match="capacity is temporarily exhausted"):
        store._connect()


def test_store_read_propagates_database_outage_instead_of_returning_empty_state(monkeypatch):
    store = _store_with_pool(size=1)

    def connect(*args, **kwargs):
        raise OSError("database unavailable")

    monkeypatch.setitem(sys.modules, "psycopg", SimpleNamespace(connect=connect))

    # An outage must not masquerade as an empty queue or silently switch to SQLite.
    with pytest.raises(OSError, match="database unavailable"):
        store.latest()
