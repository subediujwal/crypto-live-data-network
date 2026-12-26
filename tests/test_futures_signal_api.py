from fastapi.testclient import TestClient
from app import main

client = TestClient(main.app)


def test_binance_futures_scan_api_returns_scanner_contract(monkeypatch):
    monkeypatch.setattr(main.binance_futures_signal_scanner, "scan", lambda limit: {
        "schema_version": "1.0", "status": "partial",
        "requested_symbol_count": limit, "eligible_symbol_count": 8,
        "scanned_symbol_count": 3, "failed_symbol_count": 5,
        "coverage_pct": 37.5, "results": [],
        "market_type": "USD-M Futures USDT perpetual",
    })
    response = client.get("/api/v1/signals/binance-futures/scan?limit=8")
    assert response.status_code == 200
    assert response.json()["market_type"] == "USD-M Futures USDT perpetual"


def test_binance_futures_scan_api_enforces_hard_limit():
    response = client.get("/api/v1/signals/binance-futures/scan?limit=101")
    assert response.status_code == 422
