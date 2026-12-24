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
            "received_at": now.isoformat(), "completion_time_reference": "exchange_server_time",
            "completed_candles_only": True,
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
    def fake_multi_timeframe(symbol, limit, require_server_time=False):
        assert require_server_time is True
        return _market_report()
    monkeypatch.setattr(main, "get_multi_timeframe_analysis", fake_multi_timeframe)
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


def test_signal_multi_timeframe_fetch_uses_one_exchange_server_time(monkeypatch):
    server_time_ms = 1_700_000_000_000
    calls = []

    def fake_klines(symbol, interval, limit, *, server_time_ms=None):
        calls.append((interval, server_time_ms))
        now = datetime.now(timezone.utc)
        return {
            "exchange": "binance", "symbol": symbol, "timeframe": interval,
            "source": "Binance Spot OHLCV",
            "source_url": "https://data-api.binance.vision/api/v3/klines",
            "received_at": now.isoformat(),
            "completion_time_reference": "exchange_server_time" if server_time_ms else "local_receipt_time",
            "completion_time_timestamp": now.isoformat(),
            "candles": [{"is_closed": True, "close_time": (now - timedelta(minutes=1)).isoformat()}],
            "data_status": "timestamped_candles", "live_verified": False,
        }

    monkeypatch.setattr(main.binance_adapter, "get_server_time_ms", lambda: server_time_ms)
    monkeypatch.setattr(main.binance_adapter, "get_klines", fake_klines)
    monkeypatch.setattr(main, "analyze_candles", lambda candles: {
        "candle_count": 1, "sample_size": 1, "completed_candles_only": True,
    })
    monkeypatch.setattr(main.binance_adapter, "get_recent_trade", lambda symbol: {
        "exchange": "binance", "symbol": symbol, "live_verified": True,
    })

    report = main.get_multi_timeframe_analysis(
        "SERVERCLKUSDT", limit=100, require_server_time=True
    )

    assert len(calls) == 3
    assert {value for _, value in calls} == {server_time_ms}
    assert {row["completion_time_reference"] for row in report["timeframes"]} == {
        "exchange_server_time"
    }
    assert report["server_time_error"] is None


def test_signal_multi_timeframe_records_server_time_failure_and_local_clock_reference(monkeypatch):
    def fail_server_time():
        raise main.ExchangeDataError("Binance server time unavailable", status_code=503)

    def fake_klines(symbol, interval, limit, *, server_time_ms=None):
        now = datetime.now(timezone.utc)
        assert server_time_ms is None
        return {
            "exchange": "binance", "symbol": symbol, "timeframe": interval,
            "source": "Binance Spot OHLCV",
            "source_url": "https://data-api.binance.vision/api/v3/klines",
            "received_at": now.isoformat(),
            "completion_time_reference": "local_receipt_time",
            "completion_time_timestamp": now.isoformat(),
            "candles": [{"is_closed": True, "close_time": (now - timedelta(minutes=1)).isoformat()}],
            "data_status": "timestamped_candles", "live_verified": False,
        }

    monkeypatch.setattr(main.binance_adapter, "get_server_time_ms", fail_server_time)
    monkeypatch.setattr(main.binance_adapter, "get_klines", fake_klines)
    monkeypatch.setattr(main, "analyze_candles", lambda candles: {
        "candle_count": 1, "sample_size": 1, "completed_candles_only": True,
    })
    monkeypatch.setattr(main.binance_adapter, "get_recent_trade", lambda symbol: {
        "exchange": "binance", "symbol": symbol, "live_verified": True,
    })

    report = main.get_multi_timeframe_analysis(
        "SERVERDOWNUSDT", limit=100, require_server_time=True
    )

    assert report["server_time_error"]["upstream_status"] == 503
    assert {row["completion_time_reference"] for row in report["timeframes"]} == {
        "local_receipt_time"
    }
