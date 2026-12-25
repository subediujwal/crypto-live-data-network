from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.analysis.bybit_signal_api import create_bybit_signal_router


class UnavailableBybitAdapter:
    def get_klines(self, symbol, interval, limit, category, *, timeout_seconds=None):
        raise RuntimeError("upstream unavailable")

    def get_recent_trade(self, symbol, max_age_seconds=30, category="spot"):
        raise RuntimeError("upstream unavailable")


def test_public_bybit_signal_route_fails_closed_when_upstream_is_unavailable():
    app = FastAPI()
    app.include_router(create_bybit_signal_router(UnavailableBybitAdapter()))
    response = TestClient(app).get("/api/v1/analysis/bybit-signal/BTCUSDT")
    assert response.status_code == 200
    payload = response.json()
    assert payload["signal"] == "HOLD"
    assert payload["research_status"] == "insufficient_data"
    assert payload["timeframes_used"] == ["1h", "4h", "6h"]
    assert payload["data_quality"]["candle_coverage"] == "incomplete"
    assert payload["current_market"]["live_verified"] is False
    assert payload["execution_enabled"] is False


def test_public_bybit_signal_route_rejects_invalid_symbol():
    app = FastAPI()
    app.include_router(create_bybit_signal_router(UnavailableBybitAdapter()))
    response = TestClient(app).get("/api/v1/analysis/bybit-signal/!!!")
    assert response.status_code == 422
