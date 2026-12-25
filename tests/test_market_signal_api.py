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
    main._MULTI_TIMEFRAME_CANDLE_CACHE.clear()
    server_time_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    calls = []

    def fake_klines(symbol, interval, limit, *, server_time_ms=None, timeout_seconds=None):
        calls.append((interval, server_time_ms, timeout_seconds))
        interval_ms = {"1h": 3_600_000, "4h": 14_400_000, "1d": 86_400_000}[interval]
        anchor_ms = (server_time_ms // interval_ms) * interval_ms
        candles = []
        for index in range(limit):
            opened_ms = anchor_ms - interval_ms * (limit - index)
            closed_ms = opened_ms + interval_ms - 1
            opened = datetime.fromtimestamp(opened_ms / 1000, timezone.utc)
            closed = datetime.fromtimestamp(closed_ms / 1000, timezone.utc)
            candles.append({
                "open_time": opened.isoformat(), "close_time": closed.isoformat(),
                "open": "100", "high": "102", "low": "99", "close": "101",
                "volume": "10", "is_closed": closed_ms < server_time_ms,
            })
        received = datetime.now(timezone.utc)
        server_time = datetime.fromtimestamp(server_time_ms / 1000, timezone.utc)
        return {
            "exchange": "binance", "symbol": symbol, "timeframe": interval,
            "source": "Binance Spot OHLCV",
            "source_url": "https://data-api.binance.vision/api/v3/klines",
            "received_at": received.isoformat(),
            "completion_time_reference": "exchange_server_time",
            "completion_time_timestamp": server_time.isoformat(),
            "candles": candles, "data_status": "timestamped_candles", "live_verified": False,
        }

    monkeypatch.setattr(main.binance_adapter, "get_server_time_ms", lambda timeout_seconds=None: server_time_ms)
    monkeypatch.setattr(main.binance_adapter, "get_klines", fake_klines)
    monkeypatch.setattr(main, "analyze_candles", lambda candles: {
        "candle_count": len(candles), "sample_size": len(candles), "completed_candles_only": True,
    })
    monkeypatch.setattr(main.binance_adapter, "get_recent_trade", lambda symbol: {
        "exchange": "binance", "symbol": symbol, "data_status": "verified_recent_trade",
        "live_verified": True,
    })

    report = main.get_multi_timeframe_analysis(
        "SERVERCLKUSDT", limit=100, require_server_time=True
    )

    assert len(calls) == 3
    assert {value for _, value, _ in calls} == {server_time_ms}
    assert all(0 < timeout <= main.MULTI_TIMEFRAME_SIGNAL_BUNDLE_TIMEOUT_SECONDS for _, _, timeout in calls)
    assert {row["completion_time_reference"] for row in report["timeframes"]} == {"exchange_server_time"}
    assert {row["candle_count"] for row in report["timeframes"]} == {100}
    assert report["server_time_error"] is None


def test_signal_multi_timeframe_never_uses_local_clock_when_binance_server_time_fails(monkeypatch):
    monkeypatch.setattr(main, "BYBIT_DATA_ACCESS_ENABLED", True)
    main._MULTI_TIMEFRAME_CANDLE_CACHE.clear()
    binance_candle_calls = []
    bybit_calls = []

    def fail_server_time(timeout_seconds=None):
        raise main.ExchangeDataError("Binance server time unavailable", status_code=503)

    def forbidden_binance_klines(*args, **kwargs):
        binance_candle_calls.append(args)
        raise AssertionError("Binance candles must not be trusted without its exchange server time.")

    def unavailable_bybit(symbol, interval, limit, category="spot", timeout_seconds=None):
        bybit_calls.append((symbol, interval, category))
        raise main.ExchangeDataError("Bybit temporarily unavailable", status_code=503)

    monkeypatch.setattr(main.binance_adapter, "get_server_time_ms", fail_server_time)
    monkeypatch.setattr(main.binance_adapter, "get_klines", forbidden_binance_klines)
    monkeypatch.setattr(main.bybit_adapter, "get_klines", unavailable_bybit)

    with pytest.raises(main.HTTPException) as error:
        main.get_multi_timeframe_analysis(
            "SERVERDOWNUSDT", limit=100, require_server_time=True
        )

    assert error.value.status_code == 503
    assert error.value.detail["server_time_error"]["upstream_status"] == 503
    assert binance_candle_calls == []
    assert [item[1] for item in bybit_calls] == ["1h", "4h", "1d"]


def test_signal_candle_bundle_stops_at_aggregate_deadline(monkeypatch):
    import time
    import pytest

    main._MULTI_TIMEFRAME_CANDLE_CACHE.clear()
    monkeypatch.setattr(main, "MULTI_TIMEFRAME_SIGNAL_BUNDLE_TIMEOUT_SECONDS", 0.02)
    server_time_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    monkeypatch.setattr(main.binance_adapter, "get_server_time_ms", lambda timeout_seconds=None: server_time_ms)
    calls = []

    def slow_klines(symbol, interval, limit, *, server_time_ms=None, timeout_seconds=None):
        calls.append((interval, timeout_seconds))
        time.sleep(0.05)
        interval_ms = {"1h": 3_600_000, "4h": 14_400_000, "1d": 86_400_000}[interval]
        anchor_ms = (server_time_ms // interval_ms) * interval_ms
        candles = []
        for index in range(limit):
            opened_ms = anchor_ms - interval_ms * (limit - index)
            closed_ms = opened_ms + interval_ms - 1
            opened = datetime.fromtimestamp(opened_ms / 1000, timezone.utc)
            closed = datetime.fromtimestamp(closed_ms / 1000, timezone.utc)
            candles.append({
                "open_time": opened.isoformat(), "close_time": closed.isoformat(),
                "open": "100", "high": "102", "low": "99", "close": "101",
                "volume": "10", "is_closed": closed_ms < server_time_ms,
            })
        received = datetime.now(timezone.utc)
        source_time = datetime.fromtimestamp(server_time_ms / 1000, timezone.utc)
        return {
            "exchange": "binance", "symbol": symbol, "timeframe": interval,
            "source": "Binance Spot OHLCV",
            "source_url": "https://data-api.binance.vision/api/v3/klines",
            "received_at": received.isoformat(),
            "completion_time_reference": "exchange_server_time",
            "completion_time_timestamp": source_time.isoformat(),
            "candles": candles, "data_status": "timestamped_candles", "live_verified": False,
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
    monkeypatch.setattr(main, "BYBIT_DATA_ACCESS_ENABLED", True)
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
        interval_ms = interval_seconds * 1000
        server_time = now - timedelta(milliseconds=100)
        server_time_ms = int(server_time.timestamp() * 1000)
        anchor_ms = (server_time_ms // interval_ms) * interval_ms
        candles = []
        for index in range(limit):
            opened_ms = anchor_ms - interval_ms * (limit - index)
            closed_ms = opened_ms + interval_ms
            opened = datetime.fromtimestamp(opened_ms / 1000, timezone.utc)
            closed = datetime.fromtimestamp(closed_ms / 1000, timezone.utc)
            candles.append({
                "is_closed": closed_ms <= server_time_ms, "open_time": opened.isoformat(),
                "close_time": closed.isoformat(),
                "open": "100", "high": "102", "low": "99", "close": "101", "volume": "10",
            })
        return {
            "exchange": "bybit", "symbol": symbol, "timeframe": interval,
            "source": "Bybit public candles", "source_url": "https://example.invalid/bybit",
            "received_at": now.isoformat(), "source_timestamp": server_time.isoformat(),
            "source_timestamp_ms": server_time_ms, "source_age_ms": int((now-server_time).total_seconds()*1000),
            "completion_time_reference": "exchange_server_time",
            "candles": candles, "candle_count": len(candles), "data_status": "timestamped_candles",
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
    assert signal["exchange"] == "bybit"
    assert signal["current_market"]["exchange"] == "bybit"
    assert signal["data_quality"]["candle_coverage"] == "complete"
    assert signal["data_quality"]["trade_reference"] == "fresh_verified"
    assert signal["data_quality"]["fallback_used"] is True
    assert signal["data_quality"]["fallback_details"][0]["primary_upstream_status"] == 418
    assert signal["data_quality"]["fallback_details"][0]["primary_retry_after"] == "120"
    assert signal["data_quality"]["source"].startswith("Bybit Spot")
    assert signal["current_market"]["exchange"] == "bybit"
    assert signal["current_market"]["live_verified"] is True
    assert binance_calls == []  # HTTP 418 at server-time fetch prevents all later Binance requests.
    assert bybit_calls == [
        ("candles", "1h", "spot"), ("candles", "4h", "spot"),
        ("candles", "1d", "spot"), ("trade", "spot"),
    ]



def test_multi_timeframe_rejects_discontinuous_bybit_fallback_after_binance_418(monkeypatch):
    monkeypatch.setattr(main, "BYBIT_DATA_ACCESS_ENABLED", True)
    main._MULTI_TIMEFRAME_CANDLE_CACHE.clear()
    now = datetime.now(timezone.utc)
    server_time = now - timedelta(milliseconds=100)
    server_time_ms = int(server_time.timestamp() * 1000)
    bybit_requests = []
    binance_candle_requests = []
    trade_requests = []

    def banned_binance_time(timeout_seconds=None):
        raise main.ExchangeDataError(
            "Binance IP ban; honor Retry-After.", status_code=418, retry_after="120",
        )

    def should_not_fetch_binance(*args, **kwargs):
        binance_candle_requests.append(args)
        raise AssertionError("No Binance candle request is allowed during its 418 cooldown.")

    def bybit_with_gap(symbol, interval, limit, category="spot", timeout_seconds=None):
        bybit_requests.append((symbol, interval, category))
        interval_ms = {"1h": 3_600_000, "4h": 14_400_000, "1d": 86_400_000}[interval]
        anchor_ms = (server_time_ms // interval_ms) * interval_ms
        candles = []
        for index in range(limit):
            opened_ms = anchor_ms - interval_ms * (limit - index)
            if index == limit // 2:
                opened_ms += 1_000
            closed_ms = opened_ms + interval_ms
            opened = datetime.fromtimestamp(opened_ms / 1000, timezone.utc)
            closed = datetime.fromtimestamp(closed_ms / 1000, timezone.utc)
            candles.append({
                "open_time": opened.isoformat(), "close_time": closed.isoformat(),
                "open": "100", "high": "102", "low": "99", "close": "101",
                "volume": "10", "is_closed": closed_ms <= server_time_ms,
            })
        return {
            "exchange": "bybit", "symbol": symbol, "timeframe": interval,
            "source": "Bybit Spot public candles",
            "source_url": "https://example.invalid/bybit",
            "received_at": now.isoformat(), "source_timestamp": server_time.isoformat(),
            "source_timestamp_ms": server_time_ms,
            "source_age_ms": int((now-server_time).total_seconds()*1000),
            "candles": candles, "candle_count": len(candles),
            "data_status": "timestamped_candles",
        }

    def unexpected_trade(*args, **kwargs):
        trade_requests.append(args)
        raise AssertionError("A trade must not be fetched when all candle windows fail validation.")

    monkeypatch.setattr(main.binance_adapter, "get_server_time_ms", banned_binance_time)
    monkeypatch.setattr(main.binance_adapter, "get_klines", should_not_fetch_binance)
    monkeypatch.setattr(main.bybit_adapter, "get_klines", bybit_with_gap)
    monkeypatch.setattr(main.bybit_adapter, "get_recent_trade", unexpected_trade)

    with pytest.raises(main.HTTPException) as error:
        main.get_multi_timeframe_analysis("GAPTESTUSDT", limit=50, require_server_time=True)

    assert error.value.status_code == 503
    assert len(error.value.detail["results"]) == 3
    assert all(row["data_status"] == "unavailable" for row in error.value.detail["results"])
    assert all("Candle continuity validation failed" in row["error"] for row in error.value.detail["results"])
    assert [item[1] for item in bybit_requests] == ["1h", "4h", "1d"]
    assert binance_candle_requests == []
    assert trade_requests == []


def test_multi_timeframe_418_does_not_attempt_bybit_when_provider_access_is_disabled(monkeypatch):
    main._MULTI_TIMEFRAME_CANDLE_CACHE.clear()
    monkeypatch.setattr(main, "BYBIT_DATA_ACCESS_ENABLED", False)
    monkeypatch.setattr(main.binance_adapter, "get_server_time_ms", lambda timeout_seconds=None: (_ for _ in ()).throw(
        main.ExchangeDataError("Binance IP ban", status_code=418, retry_after="120")
    ))
    monkeypatch.setattr(main.bybit_adapter, "get_klines", lambda *a, **k: (_ for _ in ()).throw(
        AssertionError("Bybit must not be called while provider access is disabled.")
    ))

    with pytest.raises(main.HTTPException) as error:
        main.get_multi_timeframe_analysis("GUARDEDUSDT", limit=100, require_server_time=True)

    assert error.value.status_code == 503
    assert error.value.headers["Retry-After"] == "120"
    assert len(error.value.detail["results"]) == 3
    assert all(row["data_status"] == "unavailable" for row in error.value.detail["results"])
    assert all("Bybit fallback is disabled" in row["error"] for row in error.value.detail["results"])
