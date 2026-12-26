import json
import threading
import time

import pytest

from app.scan_jobs import ActiveScanExists, MAX_RETAINED_SCAN_JOBS, ScanJobStore, ScanJobWorker


def test_idempotency_returns_same_job_and_only_one_active_job(tmp_path):
    store = ScanJobStore(str(tmp_path / "jobs.sqlite3"))
    payload = {"quote_asset": "USDT"}
    first, created = store.create_or_get(payload, request_key="request-1")
    assert created is True

    repeated, created_again = store.create_or_get(payload, request_key="request-1")
    assert created_again is False
    assert repeated["scan_id"] == first["scan_id"]

    with pytest.raises(ActiveScanExists) as error:
        store.create_or_get({"quote_asset": "BTC"})
    assert error.value.active_job["scan_id"] == first["scan_id"]


def test_claim_heartbeat_checkpoint_and_completion_are_persisted(tmp_path):
    path = str(tmp_path / "jobs.sqlite3")
    store = ScanJobStore(path)
    created, _ = store.create_or_get({"universe_limit": 100})
    claimed = store.claim_next()
    assert claimed["scan_id"] == created["scan_id"]
    assert claimed["state"] == "running"

    assert store.heartbeat(created["scan_id"])
    assert store.checkpoint(
        created["scan_id"],
        {"schema_version": 1, "current_stage": "analysis_started"},
        {"stage": "analysis", "completed": 0, "total": 1},
    )
    assert store.finish(created["scan_id"], {
        "status": "completed",
        "decision": {"signal": "HOLD", "execution_enabled": False},
        "source_scan": {"candidate_count": 0},
    })

    reopened = ScanJobStore(path)
    job = reopened.get(created["scan_id"])
    assert job["state"] == "completed"
    assert job["result_summary"]["decision"]["signal"] == "HOLD"
    assert job["result_summary"]["candidate_count"] == 0
    assert job["progress"]["stage"] == "completed"
    assert reopened.get_result(created["scan_id"])["decision"]["signal"] == "HOLD"
    assert reopened.heartbeat(created["scan_id"]) is False


def test_stale_running_job_is_requeued_then_fails_after_resume_limit(tmp_path):
    store = ScanJobStore(str(tmp_path / "jobs.sqlite3"))
    created, _ = store.create_or_get({"universe_limit": 100})
    claimed = store.claim_next()
    assert claimed["scan_id"] == created["scan_id"]
    store.checkpoint(created["scan_id"], {
        "schema_version": 1, "current_stage": "analysis_started",
    })

    with store._connect() as db:
        db.execute(
            "UPDATE scan_jobs SET heartbeat_at_unix=? WHERE scan_id=?",
            (time.time() - 120, created["scan_id"]),
        )
    assert store.recover_stale()["requeued"] == 1
    assert store.get(created["scan_id"])["state"] == "queued"
    assert store.get(created["scan_id"])["resume_count"] == 1

    reclaimed = store.claim_next()
    assert reclaimed["checkpoint"]["current_stage"] == "analysis_started"
    with store._connect() as db:
        db.execute(
            "UPDATE scan_jobs SET heartbeat_at_unix=?, resume_count=2 WHERE scan_id=?",
            (time.time() - 120, created["scan_id"]),
        )
    assert store.recover_stale()["failed"] == 1
    job = store.get(created["scan_id"])
    assert job["state"] == "failed"
    assert job["error_code"] == "interrupted_no_resume"


def test_invalid_checkpoint_fails_closed_on_stale_recovery(tmp_path):
    store = ScanJobStore(str(tmp_path / "jobs.sqlite3"))
    job, _ = store.create_or_get({"universe_limit": 100})
    store.claim_next()
    with store._connect() as db:
        db.execute(
            "UPDATE scan_jobs SET checkpoint_json=?, heartbeat_at_unix=? WHERE scan_id=?",
            (json.dumps({"schema_version": 999}), time.time() - 120, job["scan_id"]),
        )
    assert store.recover_stale()["failed"] == 1
    assert store.get(job["scan_id"])["state"] == "failed"


def test_worker_executes_queued_job_and_persists_result(tmp_path):
    store = ScanJobStore(str(tmp_path / "jobs.sqlite3"))
    job, _ = store.create_or_get({"universe_limit": 50})
    completed = threading.Event()

    def runner(payload, checkpoint, save_checkpoint):
        assert payload["universe_limit"] == 50
        assert checkpoint["current_stage"] == "scan_discovery"
        save_checkpoint({"schema_version": 1, "current_stage": "final_verification"}, {"stage": "final_verification", "completed": 0, "total": 3})
        completed.set()
        return {"status": "completed", "decision": {"signal": "HOLD"}}

    worker = ScanJobWorker(store, runner)
    worker.start()
    worker.notify()
    try:
        assert completed.wait(3)
        deadline = time.time() + 3
        while time.time() < deadline and store.get(job["scan_id"])["state"] == "running":
            time.sleep(0.02)
        assert store.get(job["scan_id"])["state"] == "completed"
    finally:
        worker.stop()



def test_worker_periodically_recovers_job_that_becomes_stale_after_startup(tmp_path):
    store = ScanJobStore(str(tmp_path / "late-recovery.sqlite3"))
    job, _ = store.create_or_get({"universe_limit": 25})
    store.claim_next()  # Simulate a worker that died just before this process starts.
    with store._connect() as db:
        db.execute("UPDATE scan_jobs SET heartbeat_at_unix=? WHERE scan_id=?", (time.time() - 0.5, job["scan_id"]))
    completed = threading.Event()

    def runner(payload, checkpoint, save_checkpoint):
        completed.set()
        return {"status": "completed", "decision": {"signal": "HOLD"}}

    worker = ScanJobWorker(
        store,
        runner,
        recovery_interval_seconds=0.01,
        stale_after_seconds=1,
    )
    worker.start()
    try:
        assert completed.wait(3)
        deadline = time.time() + 3
        while time.time() < deadline and store.get(job["scan_id"])["state"] == "running":
            time.sleep(0.02)
        assert store.get(job["scan_id"])["state"] == "completed"
        assert store.get(job["scan_id"])["resume_count"] == 1
    finally:
        worker.stop()



def test_futures_job_status_summary_exposes_buy_sell_wait_and_unavailable_counts(tmp_path):
    store = ScanJobStore(str(tmp_path / "futures-jobs.sqlite3"))
    job, _ = store.create_or_get({"scanner_type": "binance_usdm_futures"})
    store.claim_next()
    result = {
        "scanner_type": "binance_usdm_futures",
        "status": "partial",
        "generated_at": "2026-12-26T00:00:00+00:00",
        "scan_status": "partial",
        "signal_status": "partial",
        "signals": {
            "ruleset_version": "usdm-mtf-candidate-v1",
            "coverage": {
                "signals_buy": 3,
                "signals_sell": 2,
                "signals_wait": 7,
                "unavailable": 4,
            },
        },
    }
    assert store.finish(job["scan_id"], result) is True
    summary = store.get(job["scan_id"])["result_summary"]
    assert summary == {
        "status": "partial",
        "generated_at": "2026-12-26T00:00:00+00:00",
        "decision": "usdm-mtf-candidate-v1",
        "candidate_count": 5,
        "buy_count": 3,
        "sell_count": 2,
        "wait_count": 7,
        "unavailable_count": 4,
        "scan_status": "partial",
        "signal_status": "partial",
    }



def test_public_job_metadata_includes_scanner_type_without_exposing_payload(tmp_path):
    store = ScanJobStore(str(tmp_path / "scanner-type.sqlite3"))
    job, _ = store.create_or_get({"scanner_type": "binance_usdm_futures", "max_pairs": 50})
    public = store.get(job["scan_id"])
    assert public["scanner_type"] == "binance_usdm_futures"
    assert "payload" not in public


def test_worker_heartbeat_does_not_overwrite_detailed_scanner_progress(tmp_path):
    store = ScanJobStore(str(tmp_path / "heartbeat-progress.sqlite3"))
    job, _ = store.create_or_get({"scanner_type": "binance_usdm_futures"})
    store.claim_next()
    expected = {"stage": "fetching_1h", "completed": 17, "total": 50, "weight_used": 76}
    assert store.checkpoint(
        job["scan_id"],
        {"schema_version": 1, "current_stage": "futures_scan"},
        expected,
    )
    assert store.heartbeat(job["scan_id"])
    assert store.get(job["scan_id"])["progress"] == expected


def test_completed_futures_signals_and_raw_candles_expire_on_read(tmp_path):
    store = ScanJobStore(str(tmp_path / "futures-expiry.sqlite3"))
    job, _ = store.create_or_get({"scanner_type": "binance_usdm_futures"})
    store.claim_next()

    steps = {"15m": 900_000, "1h": 3_600_000, "4h": 14_400_000}
    checked_at = int(time.time() * 1000)
    close_times = {interval: checked_at - 2 * step - 2_000 for interval, step in steps.items()}
    valid_until = min(close_times[interval] + 2 * steps[interval] for interval in steps)
    candles = {
        interval: {
            "status": "available",
            "data": [{"close_time_ms": close_times[interval]}],
            "freshness": {"status": "fresh"},
        }
        for interval in steps
    }
    timeframes = {
        interval: {
            "close_time_ms": close_times[interval],
            "quality_report": {"status": "valid", "reasons": []},
            "freshness": {"status": "fresh", "age_ms": 1_000},
        }
        for interval in steps
    }
    report = {
        "scanner_type": "binance_usdm_futures",
        "status": "complete",
        "scan_status": "complete",
        "signal_status": "complete",
        "generated_at": "2026-12-26T00:00:00+00:00",
        "scan": {"results": [{"symbol": "BTCUSDT", "candles": candles}]},
        "signals": {
            "status": "complete",
            "ruleset_version": "usdm-mtf-candidate-v2",
            "coverage": {"signals_buy": 1, "signals_sell": 0, "signals_wait": 0, "unavailable": 0},
            "results": [{
                "symbol": "BTCUSDT",
                "signal": "BUY",
                "signal_status": "candidate",
                "signal_eligible": True,
                "valid_until_ms": valid_until,
                "reasons": ["test_candidate"],
                "timeframes": timeframes,
            }],
        },
    }
    assert store.finish(job["scan_id"], report)

    expired = store.get_result(job["scan_id"], now_ms=valid_until + 1)
    row = expired["signals"]["results"][0]
    assert row["signal"] == "WAIT"
    assert row["signal_status"] == "unavailable"
    assert row["signal_eligible"] is False
    assert "research_result_expired" in row["reasons"]
    assert expired["freshness"]["status"] == "expired"
    assert all(section["status"] == "stale" for section in expired["scan"]["results"][0]["candles"].values())

    summary = store.get(job["scan_id"], now_ms=valid_until + 1)["result_summary"]
    assert summary["candidate_count"] == 0
    assert summary["buy_count"] == 0
    assert summary["unavailable_count"] == 1
    assert store.latest(now_ms=valid_until + 1)["result_summary"] == summary


def test_legacy_futures_candidate_without_expiry_is_unavailable_on_read(tmp_path):
    store = ScanJobStore(str(tmp_path / "legacy-futures-expiry.sqlite3"))
    job, _ = store.create_or_get({"scanner_type": "binance_usdm_futures"})
    store.claim_next()
    report = {
        "scanner_type": "binance_usdm_futures",
        "signals": {
            "coverage": {"signals_buy": 1, "signals_sell": 0, "signals_wait": 0, "unavailable": 0},
            "results": [{
                "symbol": "ETHUSDT", "signal": "BUY", "signal_status": "candidate",
                "signal_eligible": True, "reasons": [], "timeframes": {},
            }],
        },
    }
    assert store.finish(job["scan_id"], report)
    expired = store.get_result(job["scan_id"])
    row = expired["signals"]["results"][0]
    assert row["signal"] == "WAIT"
    assert row["signal_status"] == "unavailable"
    assert "research_result_expiry_missing" in row["reasons"]


def test_futures_checkpoint_normalizes_candle_sections_and_rehydrates_after_restart(tmp_path):
    path = str(tmp_path / "normalized-checkpoints.sqlite3")
    store = ScanJobStore(path)
    job, _ = store.create_or_get({"scanner_type": "binance_usdm_futures"})
    store.claim_next()
    candle_15m = {"status": "available", "data": [{"close_time_ms": 900_000, "close": "100"}]}
    candle_1h = {"status": "available", "data": [{"close_time_ms": 3_600_000, "close": "101"}]}
    checkpoint = {
        "schema_version": 1,
        "current_stage": "futures_scan",
        "futures_scan": {
            "current_stage": "candle_collection",
            "universe_full": {"pairs": [{"symbol": "BTCUSDT"}]},
            "results_by_symbol_delta": {
                "BTCUSDT": {
                    "symbol": "BTCUSDT",
                    "base_asset": "BTC",
                    "quote_asset": "USDT",
                    "liquidity_rank": 1,
                    "candles": {"15m": candle_15m, "1h": candle_1h},
                }
            },
        },
    }
    assert store.checkpoint(job["scan_id"], checkpoint)

    with store._connect() as db:
        raw = db.execute("SELECT checkpoint_json FROM scan_jobs WHERE scan_id=?", (job["scan_id"],)).fetchone()
        rows = db.execute(
            "SELECT symbol, interval FROM scan_job_candle_sections WHERE scan_id=? ORDER BY interval",
            (job["scan_id"],),
        ).fetchall()
        stored_scan = json.loads(raw["checkpoint_json"])["futures_scan"]
        assert "results_by_symbol" not in stored_scan
        assert "results_by_symbol_delta" not in stored_scan
        assert {(row["symbol"], row["interval"]) for row in rows} == {
            ("BTCUSDT", "15m"), ("BTCUSDT", "1h"),
        }
        db.execute("UPDATE scan_jobs SET state='queued' WHERE scan_id=?", (job["scan_id"],))

    resumed = store.claim_next()
    restored = resumed["checkpoint"]["futures_scan"]["results_by_symbol"]["BTCUSDT"]
    assert restored["candles"]["15m"] == candle_15m
    assert restored["candles"]["1h"] == candle_1h
    assert restored["liquidity_rank"] == 1


def test_completed_futures_report_stores_candles_normalized_and_restores_them_on_read(tmp_path):
    store = ScanJobStore(str(tmp_path / "normalized-result.sqlite3"))
    job, _ = store.create_or_get({"scanner_type": "binance_usdm_futures"})
    store.claim_next()
    candle = {"status": "available", "data": [{"close_time_ms": int(time.time() * 1000) - 1_000, "close": "100"}]}
    report = {
        "scanner_type": "binance_usdm_futures",
        "status": "complete",
        "scan": {
            "results": [{
                "symbol": "BTCUSDT",
                "base_asset": "BTC",
                "candles": {"15m": candle},
            }]
        },
        "signals": {
            "status": "complete",
            "ruleset_version": "usdm-mtf-candidate-v2",
            "coverage": {"signals_buy": 0, "signals_sell": 0, "signals_wait": 1, "unavailable": 0},
            "results": [{
                "symbol": "BTCUSDT",
                "signal": "WAIT",
                "signal_status": "wait",
                "signal_eligible": False,
                "valid_until_ms": int(time.time() * 1000) + 60 * 60 * 1000,
                "timeframes": {},
            }],
        },
    }
    assert store.finish(job["scan_id"], report)
    with store._connect() as db:
        raw = db.execute("SELECT checkpoint_json FROM scan_jobs WHERE scan_id=?", (job["scan_id"],)).fetchone()
        stored = json.loads(raw["checkpoint_json"])
        assert "candles" not in stored["result"]["scan"]["results"][0]
        assert len(raw["checkpoint_json"]) < 10_000
        assert db.execute(
            "SELECT COUNT(*) FROM scan_job_candle_sections WHERE scan_id=?", (job["scan_id"],)
        ).fetchone()[0] == 1

    restored = store.get_result(job["scan_id"])
    assert restored["scan"]["results"][0]["candles"]["15m"] == candle


def test_terminal_scan_job_retention_is_bounded(tmp_path):
    store = ScanJobStore(str(tmp_path / "retention.sqlite3"))
    created_ids = []
    for index in range(MAX_RETAINED_SCAN_JOBS + 3):
        job, created = store.create_or_get({"sequence": index})
        assert created
        created_ids.append(job["scan_id"])
        store.claim_next()
        assert store.finish(job["scan_id"], {"status": "completed", "decision": {"signal": "WAIT"}})
        time.sleep(0.002)

    with store._connect() as db:
        count = db.execute("SELECT COUNT(*) FROM scan_jobs").fetchone()[0]
    assert count == MAX_RETAINED_SCAN_JOBS
    assert store.get(created_ids[0]) is None
    assert store.get(created_ids[-1]) is not None


def test_schema_v1_migrates_to_normalized_candle_storage_v3(tmp_path):
    path = str(tmp_path / "schema-migration.sqlite3")
    store = ScanJobStore(path)
    with store._connect() as db:
        db.execute("UPDATE scan_job_schema SET version=1")
    migrated = ScanJobStore(path)
    with migrated._connect() as db:
        version = db.execute("SELECT version FROM scan_job_schema LIMIT 1").fetchone()["version"]
        tables = {
            row["name"] for row in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
    assert version == 3
    assert "scan_job_candle_sections" in tables
    assert "provider_cooldowns" in tables


def test_empty_compact_futures_checkpoint_still_rehydrates_normalized_candles(tmp_path):
    path = str(tmp_path / "empty-compact-checkpoint.sqlite3")
    store = ScanJobStore(path)
    job, _ = store.create_or_get({"scanner_type": "binance_usdm_futures"})
    store.claim_next()
    candle = {"status": "available", "data": [{"close_time_ms": 900_000, "close": "100"}]}
    delta = {
        "schema_version": 1,
        "current_stage": "futures_scan",
        "futures_scan": {
            "current_stage": "candle_collection",
            "results_by_symbol_delta": {
                "BTCUSDT": {
                    "symbol": "BTCUSDT",
                    "base_asset": "BTC",
                    "candles": {"15m": candle},
                }
            },
        },
    }
    assert store.checkpoint(job["scan_id"], delta)

    # The scanner emits this compact marker at its completed checkpoint.
    assert store.checkpoint(job["scan_id"], {
        "schema_version": 1,
        "current_stage": "futures_scan",
        "futures_scan": {
            "current_stage": "completed",
            "results_by_symbol": {},
        },
    })

    with store._connect() as db:
        db.execute("UPDATE scan_jobs SET state='queued' WHERE scan_id=?", (job["scan_id"],))
    resumed = store.claim_next()
    restored = resumed["checkpoint"]["futures_scan"]["results_by_symbol"]
    assert restored["BTCUSDT"]["candles"]["15m"] == candle


def test_provider_cooldown_survives_store_recreation_and_expires(tmp_path):
    path = str(tmp_path / "provider-cooldown.sqlite3")
    now_ms = int(time.time() * 1000)
    first = ScanJobStore(path)
    first.set_provider_cooldown(
        "Binance_USDM_Futures",
        now_ms + 60_000,
        418,
        "Binance HTTP 418 rate limit",
    )

    restarted = ScanJobStore(path)
    active = restarted.get_provider_cooldown("BINANCE_USDM_FUTURES", now_ms=now_ms)
    assert active is not None
    assert active["status_code"] == 418
    assert active["cooldown_until_ms"] == now_ms + 60_000
    assert active["reason"] == "Binance HTTP 418 rate limit"

    assert restarted.get_provider_cooldown("binance_usdm_futures", now_ms=now_ms + 60_001) is None
    assert restarted.get_provider_cooldown("binance_usdm_futures", now_ms=now_ms + 60_002) is None


def test_provider_cooldown_updates_do_not_shorten_an_active_ban(tmp_path):
    store = ScanJobStore(str(tmp_path / "provider-cooldown-max.sqlite3"))
    now_ms = int(time.time() * 1000)
    store.set_provider_cooldown("binance_usdm_futures", now_ms + 120_000, 418, "long ban")
    store.set_provider_cooldown("binance_usdm_futures", now_ms + 30_000, 429, "short retry")
    active = store.get_provider_cooldown("binance_usdm_futures", now_ms=now_ms)
    assert active["cooldown_until_ms"] == now_ms + 120_000
    assert active["status_code"] == 429


def test_worker_survives_transient_recovery_and_claim_store_errors():
    recovered = threading.Event()

    class FlakyStore:
        def __init__(self):
            self.recover_calls = 0
            self.claim_calls = 0

        def recover_stale(self, stale_after):
            self.recover_calls += 1
            if self.recover_calls == 1:
                raise RuntimeError("temporary SQLite recovery failure")
            return {"requeued": 0, "failed": 0}

        def claim_next(self):
            self.claim_calls += 1
            if self.claim_calls == 1:
                raise RuntimeError("temporary SQLite claim failure")
            recovered.set()
            return None

    store = FlakyStore()
    worker = ScanJobWorker(
        store,
        lambda payload, checkpoint, save_checkpoint: {},
        recovery_interval_seconds=0.01,
        base_error_backoff_seconds=0.01,
        max_error_backoff_seconds=0.02,
    )
    worker.start()
    try:
        assert recovered.wait(1.0)
        assert worker._thread is not None and worker._thread.is_alive()
        assert store.recover_calls >= 2
        assert store.claim_calls >= 2
    finally:
        worker.stop()



def test_worker_logs_runner_failure_with_scan_id(tmp_path, caplog):
    store = ScanJobStore(str(tmp_path / "failed-job.sqlite3"))
    job, _ = store.create_or_get({"universe_limit": 10})

    def runner(payload, checkpoint, save_checkpoint):
        raise RuntimeError("simulated Binance provider failure")

    worker = ScanJobWorker(store, runner)
    with caplog.at_level("ERROR", logger="app.scan_jobs"):
        worker.start()
        worker.notify()
        try:
            deadline = time.time() + 3
            while time.time() < deadline and store.get(job["scan_id"])["state"] != "failed":
                time.sleep(0.02)
            assert store.get(job["scan_id"])["state"] == "failed"
        finally:
            worker.stop()

    assert job["scan_id"] in caplog.text
    assert "simulated Binance provider failure" in caplog.text
