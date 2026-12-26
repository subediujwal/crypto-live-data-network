"""Real PostgreSQL integration tests for cross-instance scan-job guarantees.

These tests intentionally skip without DATABASE_URL. CI supplies an ephemeral
PostgreSQL service; SQLite is not accepted as a substitute for these checks.
"""
from __future__ import annotations

import os
import threading
import time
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


def test_completed_futures_report_rehydrates_normalized_candles(stores):
    first, _ = stores
    job, created = first.create_or_get(
        {"scanner_type": "binance_usdm_futures"},
        "pg-integration-normalized-candles",
    )
    assert created is True
    claimed = first.claim_next()
    assert claimed is not None and claimed["scan_id"] == job["scan_id"]
    report = {
        "scanner_type": "binance_usdm_futures",
        "status": "complete",
        "scan": {
            "results": [{
                "symbol": "BTCUSDT",
                "candles": {
                    "1h": {
                        "status": "complete",
                        "data": [{"close": 50000, "close_time_ms": 1}],
                    }
                },
            }]
        },
    }
    assert first.finish(job["scan_id"], report) is True
    result = first.get_result(job["scan_id"], now_ms=2)
    assert result["scan"]["results"][0]["candles"]["1h"]["data"][0]["close"] == 50000


def test_checkpoint_candles_survive_stale_worker_recovery(stores):
    first, second = stores
    job, created = first.create_or_get(
        {"scanner_type": "binance_usdm_futures"},
        "pg-integration-checkpoint-recovery",
    )
    assert created is True
    claimed = first.claim_next()
    assert claimed is not None
    checkpoint = {
        "schema_version": 1,
        "current_stage": "futures_scan",
        "futures_scan": {
            "results_by_symbol_delta": {
                "ETHUSDT": {
                    "exchange": "binance",
                    "candles": {
                        "1h": {
                            "status": "complete",
                            "data": [{"close": 3200, "close_time_ms": 10}],
                        }
                    },
                }
            }
        },
    }
    assert first.checkpoint(job["scan_id"], checkpoint, {"stage": "candles"}) is True
    recovery = second.recover_stale(stale_after=0)
    assert recovery == {"requeued": 1, "failed": 0}
    resumed = second.claim_next()
    assert resumed is not None and resumed["scan_id"] == job["scan_id"]
    restored = resumed["checkpoint"]["futures_scan"]["results_by_symbol"]
    assert restored["ETHUSDT"]["candles"]["1h"]["data"][0]["close"] == 3200


def test_provider_cooldown_is_durable_across_postgres_store_instances(stores):
    first, second = stores
    provider = "pg-integration-binance-futures-cooldown"
    now_ms = int(time.time() * 1000)
    first.set_provider_cooldown(
        provider,
        now_ms + 60_000,
        429,
        "rate limited during integration test",
    )

    try:
        # The second store is a separate PostgreSQL client, not shared process
        # memory. A newly constructed store must read the same durable row.
        from app.postgres_scan_jobs import PostgresScanJobStore

        restarted = PostgresScanJobStore(DATABASE_URL)
        active = second.get_provider_cooldown(provider, now_ms=now_ms)
        assert active is not None
        assert active["cooldown_until_ms"] == now_ms + 60_000
        assert active["status_code"] == 429
        assert restarted.get_provider_cooldown(provider, now_ms=now_ms)["reason"] == (
            "rate limited during integration test"
        )
    finally:
        first.clear_provider_cooldown(provider)
