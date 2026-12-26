import base64

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from starlette.requests import Request

from app import main

client = TestClient(main.app)


def _request(headers=None):
    return Request({"type": "http", "headers": headers or []})


def _enable_owner_scan(monkeypatch):
    monkeypatch.setenv("BINANCE_FUTURES_DATA_ACCESS_ENABLED", "true")
    monkeypatch.setenv("BINANCE_FUTURES_SCANNER_ENABLED", "true")
    monkeypatch.setenv("APP_ACCESS_USERNAME", "owner")
    monkeypatch.setenv("APP_ACCESS_PASSWORD", "test-only-strong-password-123")
    token = base64.b64encode(b"owner:test-only-strong-password-123").decode("ascii")
    return {"Authorization": "Basic " + token}


def test_binance_futures_scan_is_disabled_by_default(monkeypatch):
    monkeypatch.delenv("BINANCE_FUTURES_DATA_ACCESS_ENABLED", raising=False)
    monkeypatch.delenv("BINANCE_FUTURES_SCANNER_ENABLED", raising=False)
    with pytest.raises(HTTPException) as error:
        main.scan_binance_futures_signals(_request(), limit=50)
    assert error.value.status_code == 503
    assert "written data-hosting permission" in error.value.detail



def test_futures_scanner_requires_its_own_provider_flag(monkeypatch):
    monkeypatch.delenv("BINANCE_FUTURES_DATA_ACCESS_ENABLED", raising=False)
    monkeypatch.setenv("BINANCE_FUTURES_SCANNER_ENABLED", "true")
    with pytest.raises(HTTPException) as error:
        main.scan_binance_futures_signals(_request(), limit=50)
    assert error.value.status_code == 503

def test_binance_futures_scan_requires_owner_authentication(monkeypatch):
    monkeypatch.setenv("BINANCE_FUTURES_DATA_ACCESS_ENABLED", "true")
    monkeypatch.setenv("BINANCE_FUTURES_SCANNER_ENABLED", "true")
    monkeypatch.setenv("APP_ACCESS_PASSWORD", "test-only-strong-password-123")
    monkeypatch.setenv("APP_ACCESS_USERNAME", "owner")
    with pytest.raises(HTTPException) as error:
        main.scan_binance_futures_signals(_request(), limit=50)
    assert error.value.status_code == 401


def test_binance_futures_scan_api_returns_scanner_contract(monkeypatch):
    headers = _enable_owner_scan(monkeypatch)
    monkeypatch.setattr(main.binance_futures_signal_scanner, "scan", lambda limit: {
        "schema_version": "1.0", "status": "partial",
        "requested_symbol_count": limit, "eligible_symbol_count": 8,
        "scanned_symbol_count": 3, "failed_symbol_count": 5,
        "coverage_pct": 37.5, "results": [],
        "market_type": "USD-M Futures USDT perpetual",
    })
    response = client.get("/api/v1/signals/binance-futures/scan?limit=8", headers=headers)
    assert response.status_code == 200
    assert response.json()["market_type"] == "USD-M Futures USDT perpetual"


def test_binance_futures_scan_api_enforces_hard_limit(monkeypatch):
    headers = _enable_owner_scan(monkeypatch)
    response = client.get("/api/v1/signals/binance-futures/scan?limit=101", headers=headers)
    assert response.status_code == 422
