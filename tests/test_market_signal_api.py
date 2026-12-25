from datetime import datetime, timedelta, timezone

import pytest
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

    def fake_klines(symbol, interval, limit, *, server_time_ms=None, timeout_seconds=None):
        calls.append((interval, server_time_ms, timeout_seconds))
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

    monkeypatch.setattr(main.binance_adapter, "get_server_time_ms", lambda timeout_seconds=None: server_time_ms)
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
    assert {value for _, value, _ in calls} == {server_time_ms}
    assert all(0 < timeout <= main.MULTI_TIMEFRAME_SIGNAL_BUNDLE_TIMEOUT_SECONDS for _, _, timeout in calls)
    assert {row["completion_time_reference"] for row in report["timeframes"]} == {
        "exchange_server_time"
    }
    assert report["server_time_error"] is None


def test_signal_multi_timeframe_records_server_time_failure_and_local_clock_reference(monkeypatch):
    def fail_server_time(timeout_seconds=None):
        raise main.ExchangeDataError("Binance server time unavailable", status_code=503)

    def fake_klines(symbol, interval, limit, *, server_time_ms=None, timeout_seconds=None):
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


def test_signal_candle_bundle_stops_at_aggregate_deadline(monkeypatch):
    import time
    import pytest

    monkeypatch.setattr(main, "MULTI_TIMEFRAME_SIGNAL_BUNDLE_TIMEOUT_SECONDS", 0.02)
    monkeypatch.setattr(main.binance_adapter, "get_server_time_ms", lambda timeout_seconds=None: 1_700_000_000_000)
    calls = []

    def slow_klines(symbol, interval, limit, *, server_time_ms=None, timeout_seconds=None):
        calls.append((interval, timeout_seconds))
        time.sleep(0.05)
        now = datetime.now(timezone.utc)
        return {
            "exchange": "binance", "symbol": symbol, "timeframe": interval,
            "source": "Binance Spot OHLCV",
            "source_url": "https://data-api.binance.vision/api/v3/klines",
            "received_at": now.isoformat(),
            "completion_time_reference": "exchange_server_time",
            "completion_time_timestamp": now.isoformat(),
            "candles": [{"is_closed": True, "close_time": (now - timedelta(minutes=1)).isoformat()}],
            "data_status": "timestamped_candles", "live_verified": False,
        }

    monkeypatch.setattr(main.binance_adapter, "get_klines", slow_klines)
    with pytest.raises(main.HTTPException) as error:
        main.get_multi_timeframe_analysis(
            "SLOWBUNDLEUSDT", limit=100, require_server_time=True
        )

    assert error.value.status_code == 503
    rows = error.value.detail["results"]
    assert len(rows) == 3
    assert all(row["deadline_exceeded"] is True for row in rows)
    assert len(calls) == 1
    assert 0 < calls[0][1] <= 0.02


def test_signal_route_fails_closed_without_bypassing_binance_http_451(monkeypatch):
    def restricted_server_time(timeout_seconds=None):
        raise main.ExchangeDataError("Binance access restricted by HTTP 451", status_code=451)

    def should_not_fetch(*args, **kwargs):
        raise AssertionError("No candle or alternate-provider request is allowed after HTTP 451.")

    monkeypatch.setattr(main.binance_adapter, "get_server_time_ms", restricted_server_time)
    monkeypatch.setattr(main.binance_adapter, "get_klines", should_not_fetch)
    monkeypatch.setattr(main.bybit_adapter, "get_klines", should_not_fetch)
    monkeypatch.setattr(main.binance_adapter, "get_recent_trade", should_not_fetch)

    report = main.get_public_market_signal("RESTRICT451USDT")
    assert report["signal"] == "HOLD"
    assert report["data_quality"]["restricted_provider"] is True
    assert report["data_quality"]["server_time_error"]["upstream_status"] == 451
    assert all(row["restricted_provider"] is True for row in report["timeframes"])
    assert all(row["upstream_status"] == 451 for row in report["timeframes"])
    assert any("HTTP 451" in reason for reason in report["data_quality"]["reasons"])


@pytest.mark.parametrize("status_code", [403, 429, 451])
def test_signal_route_does_not_fallback_after_binance_access_or_rate_restriction(monkeypatch, status_code):
    monkeypatch.setattr(main.binance_adapter, "get_server_time_ms", lambda timeout_seconds=None: 1_700_000_000_000)
    calls = []

    def restricted_klines(symbol, interval, limit, *, server_time_ms=None, timeout_seconds=None):
        calls.append(interval)
        raise main.ExchangeDataError(
            f"Binance upstream restricted with HTTP {status_code}",
            status_code=status_code,
        )

    def should_not_fallback(*args, **kwargs):
        raise AssertionError("Bybit fallback must not be used to bypass a Binance restriction.")

    monkeypatch.setattr(main.binance_adapter, "get_klines", restricted_klines)
    monkeypatch.setattr(main.bybit_adapter, "get_klines", should_not_fallback)
    monkeypatch.setattr(main.binance_adapter, "get_recent_trade", should_not_fallback)

    report = main.get_public_market_signal(f"RESTRICTKLINE{status_code}USDT")
    assert report["signal"] == "HOLD"
    assert report["data_quality"]["restricted_provider"] is True
    assert calls == ["1h"]
    assert all(row["upstream_status"] == status_code for row in report["timeframes"])


def test_signal_handler_returns_hold_for_malformed_candle_source_timestamp(monkeypatch):
    market = _market_report()
    market["timeframes"][1]["source_timestamp"] = "not-an-iso-timestamp"
    monkeypatch.setattr(main, "get_multi_timeframe_analysis", lambda *args, **kwargs: market)
    report = main.get_public_market_signal("BTCUSDT")
    assert report["signal"] == "HOLD"
    assert report["timeframes"][1]["data_status"] == "unavailable"
    assert report["scenarios"] == {"bullish": None, "bearish": None}


def test_signal_handler_returns_hold_for_stale_recent_trade(monkeypatch):
    market = _market_report()
    stale_time = datetime.now(timezone.utc) - timedelta(seconds=90)
    market["market_observation"]["source_timestamp"] = stale_time.isoformat()
    market["market_observation"]["data_status"] = "stale_trade"
    market["market_observation"]["live_verified"] = False
    monkeypatch.setattr(main, "get_multi_timeframe_analysis", lambda *args, **kwargs: market)
    report = main.get_public_market_signal("BTCUSDT")
    assert report["signal"] == "HOLD"
    assert report["current_market"]["price"] is None
    assert report["current_market"]["live_verified"] is False


def test_multi_timeframe_uses_bybit_after_binance_418_without_mixing_trade_sources(monkeypatch):
    main._MULTI_TIMEFRAME_CANDLE_CACHE.clear()
    now = datetime.now(timezone.utc)
    binance_calls = []
    bybit_calls = []

    def binance_banned(*args, **kwargs):
        raise main.ExchangeDataError(
            "Binance IP ban; respect Retry-After.", status_code=418, retry_after="120",
        )

    def binance_klines(symbol, interval, limit, *, server_time_ms=None, timeout_seconds=None):
        binance_calls.append(interval)
        raise main.ExchangeDataError(
            "Binance IP ban cooldown.", status_code=418, retry_after="120",
        )

    def bybit_klines(symbol, interval, limit, category="spot", timeout_seconds=None):
        bybit_calls.append(("candles", interval, category))
        interval_seconds = {"1h": 3600, "4h": 14400, "1d": 86400}[interval]
        candles = []
        start = now - timedelta(seconds=interval_seconds * limit)
        for index in range(limit):
            opened = start + timedelta(seconds=interval_seconds * index)
            closed = opened + timedelta(seconds=interval_seconds)
            candles.append({
                "is_closed": True, "open_time": opened.isoformat(),
                "close_time": closed.isoformat(),
                "open": "100", "high": "102", "low": "99", "close": "101", "volume": "10",
            })
        return {
            "exchange": "bybit", "symbol": symbol, "timeframe": interval,
            "source": "Bybit public candles", "source_url": "https://example.invalid/bybit",
            "received_at": now.isoformat(), "source_timestamp": now.isoformat(),
            "source_age_ms": 100, "completion_time_reference": "exchange_server_time",
            "candles": candles, "candle_count": 1, "data_status": "timestamped_candles",
        }

    def bybit_trade(symbol, max_age_seconds=30, category="spot"):
        bybit_calls.append(("trade", category))
        return {
            "exchange": "bybit", "symbol": symbol, "price": "101", "size": "1",
            "source_timestamp": (now - timedelta(milliseconds=250)).isoformat(),
            "received_at": now.isoformat(), "source_age_ms": 250,
            "freshness": {"age_ms": 250, "max_age_ms": max_age_seconds * 1000},
            "data_status": "verified_recent_trade", "live_verified": True,
            "category": category,
        }

    monkeypatch.setattr(main.binance_adapter, "get_server_time_ms", binance_banned)
    monkeypatch.setattr(main.binance_adapter, "get_klines", binance_klines)
    monkeypatch.setattr(main.bybit_adapter, "get_klines", bybit_klines)
    monkeypatch.setattr(main.bybit_adapter, "get_recent_trade", bybit_trade)
    monkeypatch.setattr(main, "analyze_candles", lambda candles: {
        "candle_count": len(candles), "sample_size": len(candles),
        "completed_candles_only": True, "trend": "neutral",
    })

    report = main.get_multi_timeframe_analysis(
        "BTCUSDT", limit=100, require_server_time=True,
    )

    assert report["exchanges"] == ["bybit"]
    assert report["fallback_used"] is True
    assert report["restricted_provider"] is True
    assert report["market_observation"]["exchange"] == "bybit"
    assert report["market_observation"]["live_verified"] is True
    assert report["market_observation_error"] is None
    signal = main.build_market_signal_report("BTCUSDT", report)
    assert signal["data_quality"]["candle_coverage"] == "complete"
    assert signal["data_quality"]["trade_reference"] == "fresh_verified"
    assert signal["data_quality"]["fallback_used"] is True
    assert signal["data_quality"]["fallback_details"][0]["primary_upstream_status"] == 418
    assert signal["data_quality"]["fallback_details"][0]["primary_retry_after"] == "120"
    assert signal["data_quality"]["source"].startswith("Bybit Spot")
    assert signal["current_market"]["exchange"] == "bybit"
    assert signal["current_market"]["live_verified"] is True
    assert binance_calls == ["1h", "4h", "1d"]
    assert bybit_calls == [
        ("candles", "1h", "spot"), ("candles", "4h", "spot"),
        ("candles", "1d", "spot"), ("trade", "spot"),
    ]
