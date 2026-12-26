import json
"""End-to-end private HTTP tests for the USD-M Futures scan-job lifecycle.

All scanner work is supplied by a deterministic fake runner. These tests never
make network calls to Binance or enable production provider access.
"""
import base64
import threading
from types import SimpleNamespace
import time

import pytest
from fastapi.testclient import TestClient
from fastapi import HTTPException
from starlette.responses import Response

import app.main as main
from app.scan_jobs import ScanJobStore, ScanJobWorker


PASSWORD = "integration-test-password-2026"


@pytest.fixture(autouse=True)
def isolate_shared_scanner_request_budget():
    """Keep this HTTP integration test from consuming the Spot scanner's shared quota."""
    budget = main._find_request_budget_middleware(main.app)
    if budget is None:
        yield
        return
    with budget._lock:
        previous = tuple(budget._events["durable-scanner-job"])
        budget._events["durable-scanner-job"].clear()
    try:
        yield
    finally:
        with budget._lock:
            events = budget._events["durable-scanner-job"]
            events.clear()
            events.extend(previous)


def _basic(username="owner", password=PASSWORD):
    token = base64.b64encode(f"{username}:{password}".encode("utf-8")).decode("ascii")
    return {"Authorization": f"Basic {token}"}


def _enable_private_futures(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setenv("APP_ACCESS_USERNAME", "owner")
    monkeypatch.setenv("APP_ACCESS_PASSWORD", PASSWORD)
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_SCAN_ENABLED", True)
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_DATA_USE_CLEARED", True)


def test_private_authenticated_futures_scan_http_lifecycle_uses_mocked_runner(monkeypatch, tmp_path):
    _enable_private_futures(monkeypatch)
    store = ScanJobStore(str(tmp_path / "private-futures-integration.sqlite3"))
    runner_started = threading.Event()
    release_runner = threading.Event()
    runner_calls = []

    def fake_runner(payload, checkpoint, save_checkpoint):
        runner_calls.append((payload, checkpoint))
        assert checkpoint.get("scan_id")
        assert payload["scanner_type"] == "binance_usdm_futures"
        save_checkpoint(
            {
                "schema_version": 1,
                "current_stage": "candidate_analysis",
                "scan_id": checkpoint["scan_id"],
            },
            {"stage": "candidate_analysis", "completed": 7, "total": 10},
        )
        runner_started.set()
        if not release_runner.wait(timeout=5):
            raise TimeoutError("test did not release the deterministic fake runner")
        return {
            "scanner_type": "binance_usdm_futures",
            "status": "partial",
            "generated_at": "2026-12-26T00:00:00+00:00",
            "scan_status": "partial",
            "signal_status": "partial",
            "live_verified": False,
            "trading_enabled": False,
            "orders_created": False,
            "signals": {
                "ruleset_version": "integration-test-v1",
                "coverage": {
                    "signals_buy": 1,
                    "signals_sell": 0,
                    "signals_wait": 1,
                    "unavailable": 1,
                },
                "results": [
                    {
                        "symbol": "BTCUSDT",
                        "signal": "BUY",
                        "signal_status": "candidate",
                        "signal_eligible": True,
                        "valid_until_ms": int(time.time() * 1000) + 60 * 60 * 1000,
                    },
                    {
                        "symbol": "ETHUSDT",
                        "signal": "WAIT",
                        "signal_status": "wait",
                        "signal_eligible": False,
                        "valid_until_ms": int(time.time() * 1000) + 60 * 60 * 1000,
                    },
                    {
                        "symbol": "BNBUSDT",
                        "signal": "WAIT",
                        "signal_status": "unavailable",
                        "signal_eligible": False,
                    },
                ],
            },
        }

    worker = ScanJobWorker(store, fake_runner, recovery_interval_seconds=0.05)
    worker.start()
    monkeypatch.setattr(main, "_ensure_scan_job_worker", lambda: (store, worker))
    client = TestClient(main.app)
    params = {
        "max_pairs": 50,
        "candle_limit": 100,
        "request_weight_budget": 342,
        "benchmark_symbol": "BTCUSDT",
    }
    try:
        unauthorized = client.post(
            "/api/v1/scanner/futures/scan",
            params=params,
            headers={"Idempotency-Key": "private-integration-unauthorized"},
        )
        assert unauthorized.status_code == 401
        assert unauthorized.headers["www-authenticate"].startswith("Basic ")
        assert store.latest() is None

        wrong_password = client.post(
            "/api/v1/scanner/futures/scan",
            params=params,
            headers={
                **_basic(password="not-the-integration-password"),
                "Idempotency-Key": "private-integration-wrong-password",
            },
        )
        assert wrong_password.status_code == 401
        assert store.latest() is None

        accepted = main.create_usdm_futures_scanner_job(
            SimpleNamespace(headers={
                "X-Requested-With": "XMLHttpRequest",
                "Origin": "https://new-research-market-dashboard.onrender.com",
                "Sec-Fetch-Site": "same-site",
                "Idempotency-Key": "private-integration-001",
            }),
            Response(),
            max_pairs=params["max_pairs"],
            candle_limit=params["candle_limit"],
            request_weight_budget=params["request_weight_budget"],
            benchmark_symbol=params["benchmark_symbol"],
        )
        assert accepted.status_code == 202
        assert accepted.headers["cache-control"] == "no-store"
        queued = json.loads(accepted.body)
        scan_id = queued["scan_id"]
        assert queued["scanner_type"] == "binance_usdm_futures"
        assert queued["created"] is True
        assert queued["status_url"] == f"/api/v1/scanner/scans/{scan_id}"

        hidden_status = client.get(queued["status_url"])
        hidden_result = client.get(f"/api/v1/scanner/scans/{scan_id}/result")
        assert hidden_status.status_code == 401
        assert hidden_result.status_code == 401

        assert runner_started.wait(timeout=3), "worker did not start the mocked scan runner"
        running = client.get(queued["status_url"], headers=_basic())
        assert running.status_code == 200
        assert running.headers["cache-control"] == "no-store"
        assert running.json()["state"] == "running"
        assert running.json()["progress"] == {
            "stage": "candidate_analysis",
            "completed": 7,
            "total": 10,
        }

        premature_result = client.get(
            f"/api/v1/scanner/scans/{scan_id}/result",
            headers=_basic(),
        )
        assert premature_result.status_code == 409
        assert premature_result.headers["cache-control"] == "no-store"
        assert premature_result.json()["detail"]["state"] == "running"

        release_runner.set()
        deadline = time.monotonic() + 3
        completed = None
        while time.monotonic() < deadline:
            response = client.get(queued["status_url"], headers=_basic())
            assert response.status_code == 200
            completed = response.json()
            if completed["state"] == "completed":
                break
            time.sleep(0.01)

        assert completed is not None
        assert completed["state"] == "completed"
        assert completed["progress"]["stage"] == "completed"
        assert completed["result_summary"] == {
            "status": "partial",
            "generated_at": "2026-12-26T00:00:00+00:00",
            "decision": "integration-test-v1",
            "candidate_count": 1,
            "buy_count": 1,
            "sell_count": 0,
            "wait_count": 1,
            "unavailable_count": 1,
            "scan_status": "partial",
            "signal_status": "partial",
        }

        result = client.get(
            f"/api/v1/scanner/scans/{scan_id}/result",
            headers=_basic(),
        )
        assert result.status_code == 200
        assert result.headers["cache-control"] == "no-store"
        assert result.json()["signals"]["results"][0]["symbol"] == "BTCUSDT"
        assert result.json()["live_verified"] is False
        assert result.json()["orders_created"] is False

        monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_SCAN_ENABLED", False)
        monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_DATA_USE_CLEARED", False)
        revoked_status = client.get(queued["status_url"], headers=_basic())
        revoked_result = client.get(
            f"/api/v1/scanner/scans/{scan_id}/result",
            headers=_basic(),
        )
        assert revoked_status.status_code == 404
        assert revoked_result.status_code == 404
        assert len(runner_calls) == 1
    finally:
        release_runner.set()
        worker.stop(timeout=2)


def test_private_futures_http_route_fails_closed_when_data_use_gate_is_off(monkeypatch):
    _enable_private_futures(monkeypatch)
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_DATA_USE_CLEARED", False)
    monkeypatch.setattr(
        main,
        "_ensure_scan_job_worker",
        lambda: (_ for _ in ()).throw(AssertionError("closed data-use gate must not start a worker")),
    )
    request = SimpleNamespace(headers={"X-Requested-With": "XMLHttpRequest"})
    with pytest.raises(HTTPException) as error:
        main.create_usdm_futures_scanner_job(
            request,
            Response(),
            max_pairs=50,
            candle_limit=100,
            request_weight_budget=342,
            benchmark_symbol="BTCUSDT",
        )
    assert error.value.status_code == 503
    assert error.value.detail["live_scan_performed"] is False


def test_private_dashboard_chart_and_integrated_scanner_bundle_are_owner_authenticated(monkeypatch):
    """The iPhone/browser entry page and its same-origin scanner JS share one auth boundary."""
    _enable_private_futures(monkeypatch)
    client = TestClient(main.app)

    unauthenticated_page = client.get("/?futures=BTCUSDT")
    assert unauthenticated_page.status_code == 401
    assert unauthenticated_page.headers["cache-control"] == "no-store"

    unauthenticated_script = client.get("/static/app.js")
    assert unauthenticated_script.status_code == 401
    assert unauthenticated_script.headers["cache-control"] == "no-store"

    page = client.get("/?futures=BTCUSDT", headers=_basic())
    assert page.status_code == 200
    assert "futures-research" in page.text
    assert "futures-market-scanner" in page.text
    assert "/static/app.js" in page.text
    assert "futures-scan-jobs.js" not in page.text

    script = client.get("/static/app.js", headers=_basic())
    assert script.status_code == 200
    assert "/api/v1/scanner/futures/scan?" in script.text
    assert "startFuturesScan" in script.text
    assert 'credentials:"same-origin"' in script.text
    assert "localStorage" not in script.text
    assert "sessionStorage" not in script.text

    # Process liveness is the only intentionally unauthenticated application route.
    health = client.get("/api/v1/health")
    assert health.status_code == 200
