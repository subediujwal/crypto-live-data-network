import base64

from starlette.responses import Response
from fastapi.testclient import TestClient

import pytest
from fastapi import HTTPException

import app.main as main


SCAN_ID = "12345678-1234-1234-1234-123456789abc"


def _enable_private_futures(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_SCAN_ENABLED", True)
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_DATA_USE_CLEARED", True)


def _report():
    rows = [{"open_time_ms": i, "close_time_ms": i + 1, "open": 10, "high": 11,
             "low": 9, "close": 10, "volume": 100, "is_closed": True}
            for i in range(40)]
    return {
        "scanner_type": "binance_usdm_futures",
        "generated_at": "2026-12-26T00:00:00+00:00",
        "scan": {"results": [
            {"symbol": "ETHUSDT", "candles": {interval: {"data": rows} for interval in ("15m", "1h", "4h")}},
            {"symbol": "BTCUSDT", "candles": {interval: {"data": rows} for interval in ("15m", "1h", "4h")}},
        ]},
        "signals": {"benchmark": {"symbol": "BTCUSDT"}},
    }


def _route(**kwargs):
    values = {
        "scan_id": SCAN_ID,
        "symbol": "ethusdt",
        "response": Response(),
        "initial_equity": 10_000.0,
        "fee_bps_per_side": 6.0,
        "slippage_bps_per_side": 5.0,
        "risk_per_trade": 0.01,
        "max_leverage": 1.0,
        "folds": 3,
    }
    values.update(kwargs)
    return main.backtest_futures_scan_result(**values)


def test_backtest_route_is_hidden_in_public_mode(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_SCAN_ENABLED", True)
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_DATA_USE_CLEARED", True)
    monkeypatch.setattr(main, "_ensure_scan_job_worker", lambda: pytest.fail("must not access storage"))
    with pytest.raises(HTTPException) as error:
        _route()
    assert error.value.status_code == 404


def test_backtest_route_requires_both_futures_provider_gates(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_SCAN_ENABLED", True)
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_DATA_USE_CLEARED", False)
    monkeypatch.setattr(main, "_ensure_scan_job_worker", lambda: pytest.fail("must not access storage"))
    with pytest.raises(HTTPException) as error:
        _route()
    assert error.value.status_code == 404


@pytest.mark.parametrize("state", ["queued", "running", "failed"])
def test_backtest_route_requires_completed_futures_scan(monkeypatch, state):
    _enable_private_futures(monkeypatch)

    class Store:
        def get(self, scan_id):
            return {"scanner_type": "binance_usdm_futures", "state": state}

    monkeypatch.setattr(main, "_ensure_scan_job_worker", lambda: (Store(), None))
    with pytest.raises(HTTPException) as error:
        _route()
    assert error.value.status_code == 409


def test_backtest_route_uses_asset_and_benchmark_candles_and_never_claims_live(monkeypatch):
    _enable_private_futures(monkeypatch)
    report = _report()

    class Store:
        def get(self, scan_id):
            assert scan_id == SCAN_ID
            return {"scanner_type": "binance_usdm_futures", "state": "completed"}

        def get_result(self, scan_id):
            return report

    captured = {}

    def fake_backtest(symbol, candles, benchmark_candles, **kwargs):
        captured.update(
            symbol=symbol,
            candles=candles,
            benchmark_candles=benchmark_candles,
            kwargs=kwargs,
        )
        return {"status": "insufficient_history", "live_verified": False}

    monkeypatch.setattr(main, "_ensure_scan_job_worker", lambda: (Store(), None))
    monkeypatch.setattr(main, "run_usdm_futures_backtest", fake_backtest)
    response = Response()
    result = _route(response=response)

    assert result.status_code == 200
    assert result.headers["cache-control"] == "no-store"
    assert captured["symbol"] == "ETHUSDT"
    assert all(len(captured["candles"][interval]) == 40 for interval in ("15m", "1h", "4h"))
    assert all(len(captured["benchmark_candles"][interval]) == 40 for interval in ("15m", "1h", "4h"))
    assert captured["kwargs"]["benchmark_symbol"] == "BTCUSDT"
    assert captured["kwargs"]["funding_events"] is None
    assert result.body
    assert b'"funding_events_included":false' in result.body
    assert b'"research_only":true' in result.body
    assert b'"orders_created":false' in result.body


def test_backtest_route_rejects_asset_missing_from_completed_scan(monkeypatch):
    _enable_private_futures(monkeypatch)
    report = _report()
    report["scan"]["results"] = [report["scan"]["results"][1]]

    class Store:
        def get(self, scan_id):
            return {"scanner_type": "binance_usdm_futures", "state": "completed"}

        def get_result(self, scan_id):
            return report

    monkeypatch.setattr(main, "_ensure_scan_job_worker", lambda: (Store(), None))
    with pytest.raises(HTTPException) as error:
        _route()
    assert error.value.status_code == 404


def test_backtest_route_rejects_malformed_scan_id_before_storage_access(monkeypatch):
    _enable_private_futures(monkeypatch)
    monkeypatch.setattr(main, "_ensure_scan_job_worker", lambda: pytest.fail("must not access storage"))
    with pytest.raises(HTTPException) as error:
        _route(scan_id="not-a-uuid")
    assert error.value.status_code == 422


def test_backtest_http_route_requires_owner_basic_auth_and_returns_bounded_result(monkeypatch):
    _enable_private_futures(monkeypatch)
    monkeypatch.setenv("APP_ACCESS_USERNAME", "owner")
    monkeypatch.setenv("APP_ACCESS_PASSWORD", "test-password-at-least-16")
    report = _report()

    class Store:
        def get(self, scan_id):
            return {"scanner_type": "binance_usdm_futures", "state": "completed"}

        def get_result(self, scan_id):
            return report

    monkeypatch.setattr(main, "_ensure_scan_job_worker", lambda: (Store(), None))
    monkeypatch.setattr(
        main,
        "run_usdm_futures_backtest",
        lambda *args, **kwargs: {
            "status": "completed",
            "symbol": "ETHUSDT",
            "in_sample": {"trade_count": 0},
            "out_of_sample": {"trade_count": 0},
            "funding": {"status": "not_supplied"},
            "live_verified": False,
            "orders_created": False,
        },
    )
    credentials = base64.b64encode(b"owner:test-password-at-least-16").decode("ascii")
    with TestClient(main.app) as client:
        path = f"/api/v1/scanner/scans/{SCAN_ID}/backtest/ETHUSDT"
        unauthenticated = client.post(path)
        assert unauthenticated.status_code == 401
        assert unauthenticated.headers.get("www-authenticate", "").startswith("Basic")
        authorized = client.post(
            path,
            headers={"Authorization": f"Basic {credentials}"},
        )
    assert authorized.status_code == 200
    assert authorized.headers["cache-control"] == "no-store"
    assert authorized.json()["backtest_context"]["research_only"] is True
    assert authorized.json()["backtest_context"]["orders_created"] is False


def test_backtest_http_route_enforces_query_parameter_bounds(monkeypatch):
    _enable_private_futures(monkeypatch)
    monkeypatch.setenv("APP_ACCESS_USERNAME", "owner")
    monkeypatch.setenv("APP_ACCESS_PASSWORD", "test-password-at-least-16")
    monkeypatch.setattr(main, "_ensure_scan_job_worker", lambda: (object(), None))
    credentials = base64.b64encode(b"owner:test-password-at-least-16").decode("ascii")
    with TestClient(main.app) as client:
        response = client.post(
            f"/api/v1/scanner/scans/{SCAN_ID}/backtest/ETHUSDT?max_leverage=3",
            headers={"Authorization": f"Basic {credentials}"},
        )
    assert response.status_code == 422
