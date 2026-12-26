"""Real PostgreSQL integration tests for cross-instance scan-job guarantees.

These tests intentionally skip without DATABASE_URL. CI supplies an ephemeral
PostgreSQL service; SQLite is not accepted as a substitute for these checks.
"""
from __future__ import annotations

import os
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

DATABASE_URL = os.getenv("DATABASE_URL")
pytestmark = pytest.mark.skipif(not DATABASE_URL, reason="requires a real PostgreSQL DATABASE_URL")


@pytest.fixture()
def stores(monkeypatch):
    monkeypatch.setenv("APP_ENV", "test")
    from app.postgres_scan_jobs import PostgresScanJobStore

    first = PostgresScanJobStore(DATABASE_URL)
    second = PostgresScanJobStore(DATABASE_URL)
    yield first, second
    import psycopg
    with psycopg.connect(DATABASE_URL) as db:
        db.execute(
            "DELETE FROM scan_jobs WHERE request_key LIKE 'pg-integration-%'"
        )


def test_concurrent_same_idempotency_key_returns_one_job(stores):
    first, second = stores
    barrier = threading.Barrier(2)

    def submit(store):
        barrier.wait(timeout=5)
        return store.create_or_get({"scanner_type": "spot"}, "pg-integration-idempotent")

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(submit, (first, second)))

    assert results[0][0]["scan_id"] == results[1][0]["scan_id"]
    assert sorted(created for _, created in results) == [False, True]


def test_concurrent_admission_allows_only_one_active_job(stores):
    first, second = stores
    barrier = threading.Barrier(2)

    def submit(index, store):
        barrier.wait(timeout=5)
        try:
            job, created = store.create_or_get(
                {"scanner_type": "spot", "request": index},
                f"pg-integration-admission-{index}",
            )
            return ("created", job["scan_id"], created)
        except Exception as exc:
            from app.scan_jobs import ActiveScanExists
            if isinstance(exc, ActiveScanExists):
                return ("blocked", exc.active_job["scan_id"], False)
            raise

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda pair: submit(*pair), enumerate((first, second))))

    assert sum(result[0] == "created" for result in results) == 1
    assert sum(result[0] == "blocked" for result in results) == 1


def test_two_independent_workers_cannot_claim_one_job_twice(stores):
    first, second = stores
    job, created = first.create_or_get(
        {"scanner_type": "spot"}, "pg-integration-claim"
    )
    assert created is True
    barrier = threading.Barrier(2)

    def claim(store):
        barrier.wait(timeout=5)
        return store.claim_next()

    with ThreadPoolExecutor(max_workers=2) as pool:
        claimed = list(pool.map(claim, (first, second)))

    successful = [item for item in claimed if item is not None]
    assert len(successful) == 1
    assert successful[0]["scan_id"] == job["scan_id"]
    assert successful[0]["state"] == "running"
