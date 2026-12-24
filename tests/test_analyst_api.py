from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app import main
from app.main import app
from app.request_budget import DEFAULT_GLOBAL_REQUEST_BUDGETS

client = TestClient(app)


def _candles(count=80):
    rows = []
    for index in range(count):
        close = 100 + index * 0.2 + ((index % 5) - 2) * 0.03
        rows.append({
            "open": str(close - 0.1),
            "high": str(close + 1.0),
            "low": str(close - 1.0),
            "close": str(close),
            "volume": "25",
            "open_time": str(index * 900000),
            "close_time": str((index + 1) * 900000),
            "is_closed": True,
        })
    return rows


class FakeBinance:
    def __init__(self, *, failed_intervals=(), stale_trade=False):
        self.failed_intervals = set(failed_intervals)
        self.stale_trade = stale_trade
        self.candle_calls = []
        self.trade_calls = 0

    def get_klines(self, symbol, interval, limit):
        self.candle_calls.append((symbol, interval, limit))
        if interval in self.failed_intervals:
            raise main.ExchangeDataError("temporary candle provider failure", status_code=429, retry_after="7")
        return {
            "exchange": "binance",
            "symbol": symbol,
            "timeframe": interval,
            "source": "Binance Spot public REST API",
            "source_url": f"https://api.binance.com/api/v3/klines?symbol={symbol}&interval={interval}",
            "received_at": datetime.now(timezone.utc).isoformat(),
            "data_status": "timestamped_candles",
            "live_verified": False,
            "candles": _candles(limit),
        }

    def get_recent_trade(self, symbol, max_age_seconds=30):
        self.trade_calls += 1
        now = datetime.now(timezone.utc)
        event = now - timedelta(seconds=90 if self.stale_trade else 1)
        return {
            "exchange": "binance",
            "symbol": symbol,
            "price": "120.0",
            "source": "Binance Spot public REST API",
            "source_url": f"https://api.binance.com/api/v3/trades?symbol={symbol}&limit=1",
            "source_timestamp": event.isoformat(),
            "received_at": now.isoformat(),
            "data_status": "stale_trade" if self.stale_trade else "verified_recent_trade",
            "live_verified": not self.stale_trade,
        }


@pytest.fixture(autouse=True)
def clear_analyst_cache():
    main._ANALYST_CANDLE_CACHE.clear()


def test_analyst_route_returns_five_timeframe_research_with_source_provenance(monkeypatch):
    adapter = FakeBinance()
    monkeypatch.setattr(main, "binance_adapter", adapter)

    response = client.get("/api/v1/research/analyst/BTCUSDT?limit=80")

    assert response.status_code == 200
    body = response.json()
    assert body["symbol"] == "BTCUSDT"
    assert body["exchange"] == "binance"
    assert body["product_type"] == "spot"
    assert body["schema_version"] == "2.0"
    assert body["research_status"] == "conditional_scenarios"
    assert body["is_trading_signal"] is False
    assert body["execution_enabled"] is False
    assert body["data_quality"]["candle_coverage_status"] == "complete"
    assert body["data_quality"]["reference_trade_status"] == "fresh"
    assert [row["timeframe"] for row in body["timeframes"]] == ["15m", "1h", "4h", "6h", "1d"]
    assert all(row["completed_candles"] >= 34 for row in body["timeframes"])
    assert all(row["data_status"] == "historical_ohlcv" for row in body["timeframes"])
    assert body["current_market"]["quote_currency"] == "USDT"
    assert body["data_quality"]["venue_spread_status"] == "insufficient_quote_compatible_venues"
    assert len(adapter.candle_calls) == 5
    assert adapter.trade_calls == 1


def test_analyst_route_caches_candles_but_refreshes_trade_each_request(monkeypatch):
    adapter = FakeBinance()
    monkeypatch.setattr(main, "binance_adapter", adapter)

    first = client.get("/api/v1/research/analyst/BTCUSDT?limit=80")
    second = client.get("/api/v1/research/analyst/BTCUSDT?limit=80")

    assert first.status_code == second.status_code == 200
    assert first.json()["candle_cache_status"] == "fresh"
    assert second.json()["candle_cache_status"] == "cached"
    assert len(adapter.candle_calls) == 5
    assert adapter.trade_calls == 2


def test_analyst_route_reports_partial_candle_coverage_without_fabricating_missing_data(monkeypatch):
    adapter = FakeBinance(failed_intervals={"15m"})
    monkeypatch.setattr(main, "binance_adapter", adapter)

    response = client.get("/api/v1/research/analyst/BTCUSDT?limit=80")

    assert response.status_code == 200
    body = response.json()
    assert body["data_quality"]["candle_coverage_status"] == "partial"
    assert body["data_quality"]["successful_timeframes"] == 4
    assert body["data_quality"]["missing_timeframes"] == ["15m"]
    missing = next(row for row in body["timeframes"] if row["timeframe"] == "15m")
    assert missing["data_status"] == "unavailable"
    assert missing["analysis"] is None
    assert missing["error"] == "temporary candle provider failure"


def test_analyst_route_withholds_scenarios_when_recent_trade_is_stale(monkeypatch):
    adapter = FakeBinance(stale_trade=True)
    monkeypatch.setattr(main, "binance_adapter", adapter)

    response = client.get("/api/v1/research/analyst/BTCUSDT?limit=80")

    assert response.status_code == 200
    body = response.json()
    assert body["research_status"] == "no_opportunity"
    assert body["scenarios"]["bullish"] is None
    assert body["scenarios"]["bearish"] is None
    assert body["data_quality"]["reference_trade_status"] == "unavailable"


@pytest.mark.parametrize("symbol", ["BTCUSDT!", "BTC", "BTCXYZ"])
def test_analyst_route_rejects_invalid_or_unsupported_pairs(symbol, monkeypatch):
    adapter = FakeBinance()
    monkeypatch.setattr(main, "binance_adapter", adapter)

    response = client.get(f"/api/v1/research/analyst/{symbol}")

    assert response.status_code == 422
    assert adapter.candle_calls == []
    assert adapter.trade_calls == 0


def test_analyst_route_is_in_openapi_and_uses_shared_analysis_budget():
    assert "/api/v1/research/analyst/{symbol}" in app.openapi()["paths"]
    assert any(
        rule.name == "analysis-candles" and rule.path == "/api/v1/research/analyst/"
        for rule in DEFAULT_GLOBAL_REQUEST_BUDGETS
    )
