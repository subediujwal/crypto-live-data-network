from datetime import datetime, timezone, timedelta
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
    app.include_router(create_bybit_signal_router(UnavailableBybitAdapter(), provider_access_enabled=True))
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


def _valid_market(symbol, interval, now):
    from datetime import timedelta
    from app.analysis.bybit_signal import INTERVAL_MS
    step = INTERVAL_MS[interval]
    now_ms = int(now.timestamp() * 1000)
    latest_open_ms = (now_ms // step) * step - step
    candles = []
    for index in range(60):
        opened = datetime.fromtimestamp((latest_open_ms - (59-index)*step)/1000, timezone.utc)
        closed = opened + timedelta(milliseconds=step)
        base = 100 + index * 0.048 + (index % 5) * 0.112
        candles.append({
            "open_time": opened.isoformat(), "close_time": closed.isoformat(),
            "open": str(base-0.05), "high": str(base+0.4), "low": str(base-0.4),
            "close": str(base), "volume": "10", "is_closed": closed <= now,
        })
    return {
        "exchange": "bybit", "category": "spot", "symbol": symbol, "timeframe": interval,
        "source": "Bybit Spot OHLCV", "source_url": "https://api.bybit.com/v5/market/kline",
        "source_timestamp": now.isoformat(), "source_timestamp_ms": now_ms,
        "source_age_ms": 0, "received_at": now.isoformat(), "candles": candles,
    }


class ValidBybitAdapter:
    def get_klines(self, symbol, interval, limit, category, *, timeout_seconds=None):
        return _valid_market(symbol, interval, datetime.now(timezone.utc))

    def get_recent_trade(self, symbol, max_age_seconds=30, category="spot"):
        now = datetime.now(timezone.utc)
        return {
            "exchange": "bybit", "category": "spot", "symbol": symbol, "price": "103.4",
            "source": "Bybit Spot recent public trade",
            "source_url": "https://api.bybit.com/v5/market/recent-trade",
            "source_timestamp": (now-timedelta(seconds=2)).isoformat(),
            "received_at": now.isoformat(), "data_status": "verified_recent_trade",
            "live_verified": True,
        }


def test_public_bybit_signal_route_returns_source_aware_potential_setup():
    from datetime import datetime, timezone, timedelta
    app = FastAPI()
    app.include_router(create_bybit_signal_router(ValidBybitAdapter(), provider_access_enabled=True))
    response = TestClient(app).get("/api/v1/analysis/bybit-signal/BTCUSDT")
    assert response.status_code == 200
    payload = response.json()
    assert payload["signal"] == "HOLD"
    assert payload["research_status"] == "potential_setup_awaiting_confirmation"
    assert payload["api_contract"]["timeframes"] == ["1h", "4h", "6h"]
    assert payload["request_errors"] == []
    assert payload["current_market"]["live_verified"] is True


class MustNotCallBybitAdapter:
    def get_klines(self, *args, **kwargs):
        raise AssertionError("Bybit candles must not be requested while provider permission is unverified.")

    def get_recent_trade(self, *args, **kwargs):
        raise AssertionError("Bybit trades must not be requested while provider permission is unverified.")


def test_bybit_signal_route_is_disabled_by_default_without_provider_clearance(monkeypatch):
    monkeypatch.delenv("BYBIT_SIGNAL_DATA_ACCESS_ENABLED", raising=False)
    app = FastAPI()
    app.include_router(create_bybit_signal_router(MustNotCallBybitAdapter()))
    response = TestClient(app).get("/api/v1/analysis/bybit-signal/BTCUSDT")
    assert response.status_code == 503
    detail = response.json()["detail"]
    assert detail["source"] == "bybit_spot"
    assert detail["provider_access_enabled"] is False
    assert detail["policy_gate"] == "provider_terms_review"
    assert detail["terms_url"].endswith(".pdf")
