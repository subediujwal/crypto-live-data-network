from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app import main


client = TestClient(main.app)


def _market_report():
    now = datetime.now(timezone.utc)
    rows = []
    for interval in ("1h", "4h", "1d"):
        rows.append({
            "timeframe": interval, "exchange": "binance", "symbol": "BTCUSDT",
            "source": "Binance Spot OHLCV",
            "source_url": "https://data-api.binance.vision/api/v3/klines",
            "source_timestamp": (now - timedelta(minutes=1)).isoformat(),
            "received_at": now.isoformat(), "completed_candles_only": True,
            "finality_reference": "binance_server_time",
            "analysis": {
                "sample_size": 100, "completed_candles_only": True,
                "trend": "bullish", "rsi_14": 60, "macd_histogram": 1,
                "breakout": "bullish", "market_structure": "higher_highs_higher_lows",
                "atr_14": 10, "support_levels": [90], "resistance_levels": [110],
            },
        })
    return {
        "symbol": "BTCUSDT", "exchange": "binance", "fallback_used": False,
        "market_observation": {
            "exchange": "binance", "symbol": "BTCUSDT", "price": "100",
            "source": "Binance Spot public trade",
            "source_url": "https://api.binance.com/api/v3/trades?symbol=BTCUSDT",
            "source_timestamp": (now - timedelta(seconds=2)).isoformat(),
            "received_at": now.isoformat(), "data_status": "verified_recent_trade",
            "live_verified": True,
        },
        "timeframes": rows,
    }


def test_public_signal_route_returns_conditional_research_without_execution(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    monkeypatch.setattr(main, "get_multi_timeframe_analysis", lambda symbol, limit: _market_report())
    response = client.get("/api/v1/analysis/signal/BTCUSDT")
    assert response.status_code == 200
    report = response.json()
    assert report["signal"] == "BUY"
    assert report["is_trading_signal"] is False
    assert report["execution_enabled"] is False


def test_public_signal_route_rejects_unsupported_quote_before_provider_fetch(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    calls = []
    monkeypatch.setattr(main, "get_multi_timeframe_analysis", lambda *args, **kwargs: calls.append(args))
    response = client.get("/api/v1/analysis/signal/BTCEUR")
    assert response.status_code == 422
    assert calls == []


def test_public_signal_route_returns_hold_for_malformed_candle_provenance(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    market = _market_report()
    market["timeframes"][1]["source_timestamp"] = "not-an-iso-timestamp"
    monkeypatch.setattr(main, "get_multi_timeframe_analysis", lambda symbol, limit: market)
    response = client.get("/api/v1/analysis/signal/BTCUSDT")
    assert response.status_code == 200
    report = response.json()
    assert report["signal"] == "HOLD"
    assert report["research_status"] == "no_opportunity"
    assert report["timeframes"][1]["data_status"] == "unavailable"
    assert report["scenarios"]["bullish"] is None


def test_public_signal_route_returns_hold_when_trade_is_stale(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    market = _market_report()
    stale = datetime.now(timezone.utc) - timedelta(seconds=90)
    market["market_observation"]["source_timestamp"] = stale.isoformat()
    market["market_observation"]["data_status"] = "stale_trade"
    market["market_observation"]["live_verified"] = False
    monkeypatch.setattr(main, "get_multi_timeframe_analysis", lambda symbol, limit: market)
    response = client.get("/api/v1/analysis/signal/BTCUSDT")
    assert response.status_code == 200
    report = response.json()
    assert report["signal"] == "HOLD"
    assert report["current_market"]["price"] is None
    assert report["current_market"]["live_verified"] is False


def test_public_signal_route_returns_hold_and_never_falls_back_after_binance_451(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    bybit_calls = []
    trade_calls = []

    class NoCache:
        def get_or_create(self, key, loader):
            return loader(), "miss", 0.0

    monkeypatch.setattr(main, "_MULTI_TIMEFRAME_CANDLE_CACHE", NoCache())

    def restricted(*args, **kwargs):
        raise main.ExchangeDataError("Binance regional restriction", status_code=451)

    def forbidden_fallback(*args, **kwargs):
        bybit_calls.append(args)
        raise AssertionError("Bybit fallback must not run after Binance HTTP 451")

    def forbidden_trade(*args, **kwargs):
        trade_calls.append(args)
        raise AssertionError("A trade request must not run without three eligible Binance candle windows")

    monkeypatch.setattr(main.binance_adapter, "get_klines", restricted)
    monkeypatch.setattr(main.bybit_adapter, "get_klines", forbidden_fallback)
    monkeypatch.setattr(main.binance_adapter, "get_recent_trade", forbidden_trade)

    response = client.get("/api/v1/analysis/signal/BTCUSDT")
    assert response.status_code == 200
    report = response.json()
    assert report["signal"] == "HOLD"
    assert report["research_status"] == "no_opportunity"
    assert all(row["data_status"] == "unavailable" for row in report["timeframes"])
    assert all(row["upstream_status"] == 451 for row in report["timeframes"])
    assert any("HTTP 451" in reason for reason in report["data_quality"]["reasons"])
    assert bybit_calls == []
    assert trade_calls == []
