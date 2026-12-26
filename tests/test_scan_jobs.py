import json
import threading
import time

import pytest

from app.scan_jobs import ActiveScanExists, ScanJobStore, ScanJobWorker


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
