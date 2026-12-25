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


@pytest.mark.parametrize("status_code", [403, 418, 429, 451])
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



def test_homepage_signal_endpoint_returns_five_source_gated_markets_and_caches(monkeypatch):
    monkeypatch.setattr(main, "HOMEPAGE_SIGNAL_SYMBOLS", ("BTCUSDT", "ETHUSDT", "BNBUSDT", "XRPUSDT", "SOLUSDT"))
    calls = []

    def fake_signal(symbol):
        calls.append(symbol)
        return {
            "symbol": symbol,
            "signal": "BUY" if symbol == "BTCUSDT" else "HOLD",
            "research_status": "conditional_scenario" if symbol == "BTCUSDT" else "no_opportunity",
            "price": 100.0 if symbol == "BTCUSDT" else None,
            "quote_currency": "USDT",
            "live_verified": symbol == "BTCUSDT",
            "source_timestamp": datetime.now(timezone.utc).isoformat() if symbol == "BTCUSDT" else None,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "data_quality": {"reasons": [] if symbol == "BTCUSDT" else ["No eligible setup."]},
        }

    monkeypatch.setattr(main, "_homepage_signal_for_symbol", fake_signal)
    monkeypatch.setattr(main, "_homepage_signal_cache", {"cached_at": 0.0, "report": None})

    first = client.get("/api/v1/analysis/homepage-signals")
    assert first.status_code == 200
    payload = first.json()
    assert payload["report_type"] == "homepage_multi_coin_signals"
    assert payload["coverage"] == ["BTCUSDT", "ETHUSDT", "BNBUSDT", "XRPUSDT", "SOLUSDT"]
    assert [item["symbol"] for item in payload["results"]] == payload["coverage"]
    assert [item["signal"] for item in payload["results"]] == ["BUY", "HOLD", "HOLD", "HOLD", "HOLD"]
    assert payload["results"][0]["live_verified"] is True
    assert payload["results"][1]["price"] is None
    assert len(calls) == 5

    second = client.get("/api/v1/analysis/homepage-signals")
    assert second.status_code == 200
    assert second.json()["cache_status"] == "cached"
    assert len(calls) == 5



def test_homepage_signal_endpoint_fails_fast_when_another_refresh_holds_lock():
    assert main._homepage_signal_lock.acquire(blocking=False)
    try:
        response = client.get("/api/v1/analysis/homepage-signals")
    finally:
        main._homepage_signal_lock.release()

    assert response.status_code == 503
    assert response.headers["retry-after"] == "1"
    assert response.json()["detail"]["data_status"] == "temporarily_unavailable"



def test_homepage_signal_uses_one_shared_deadline_for_all_five_markets(monkeypatch):
    from types import SimpleNamespace

    clock = [100.0]
    timeouts = []
    cancelled = []

    class FakeFuture:
        def __init__(self, symbol):
            self.symbol = symbol

        def result(self, timeout):
            timeouts.append(timeout)
            if timeout < 6.0:
                clock[0] += timeout
                raise main.FutureTimeoutError()
            clock[0] += 6.0
            return {
                "symbol": self.symbol, "signal": "HOLD",
                "research_status": "no_opportunity", "price": None,
                "quote_currency": "USDT", "live_verified": False,
                "source_timestamp": None, "generated_at": datetime.now(timezone.utc).isoformat(),
                "data_quality": {"reasons": ["No eligible setup."]},
            }

        def cancel(self):
            cancelled.append(self.symbol)
            return True

    class FakeExecutor:
        def submit(self, function, symbol):
            return FakeFuture(symbol)

    monkeypatch.setattr(main, "_homepage_signal_lock", main.threading.Lock())
    monkeypatch.setattr(main, "_homepage_signal_cache", {"cached_at": 0.0, "report": None})
    monkeypatch.setattr(main, "_ANALYST_FETCH_EXECUTOR", FakeExecutor())
    monkeypatch.setattr(main, "HOMEPAGE_SIGNAL_SYMBOLS", ("BTCUSDT", "ETHUSDT", "BNBUSDT", "XRPUSDT", "SOLUSDT"))
    monkeypatch.setattr(main, "time", SimpleNamespace(monotonic=lambda: clock[0]))

    response = client.get("/api/v1/analysis/homepage-signals")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "partial"
    assert len(payload["results"]) == 5
    expected_total = main.HOMEPAGE_SIGNAL_TOTAL_TIMEOUT_SECONDS
    expected_timeouts = []
    expected_cancelled = []
    expected_statuses = []
    remaining = expected_total
    for symbol in ("BTCUSDT", "ETHUSDT", "BNBUSDT", "XRPUSDT", "SOLUSDT"):
        if remaining <= 0:
            expected_cancelled.append(symbol)
            expected_statuses.append("timeout")
            continue
        expected_timeouts.append(remaining)
        if remaining < 6.0:
            expected_cancelled.append(symbol)
            expected_statuses.append("timeout")
            remaining = 0
        else:
            expected_statuses.append("no_opportunity")
            remaining -= 6.0
    assert timeouts == expected_timeouts
    assert cancelled == expected_cancelled
    assert [item["research_status"] for item in payload["results"]] == expected_statuses



def test_homepage_signal_mapper_preserves_conditional_scenario_and_evidence(monkeypatch):
    scenario = {
        "status": "conditional",
        "entry_reference_range": {"trigger": 105.0, "low": 103.0, "high": 107.0},
        "invalidation_level": 95.0,
        "targets": [120.0, 135.0],
        "activation_condition": "A completed 4h candle closes above the reference trigger.",
    }
    evidence = {"score": 90, "trend_votes": 3, "momentum_votes": 6}
    report = {
        "signal": "BUY",
        "signal_direction": "bullish",
        "research_status": "conditional_scenario",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "current_market": {
            "price": 100.0, "quote_currency": "USDT", "live_verified": True,
            "source": "Binance Spot public trade",
            "source_timestamp": datetime.now(timezone.utc).isoformat(),
        },
        "scenarios": {"bullish": scenario, "bearish": None},
        "evidence": {"bullish": evidence, "bearish": None},
        "data_quality": {"reasons": []},
    }
    monkeypatch.setattr(main, "get_multi_timeframe_analysis", lambda *args, **kwargs: {"timeframes": []})
    monkeypatch.setattr(main, "build_market_signal_report", lambda *args, **kwargs: report)

    result = main._homepage_signal_for_symbol("BTCUSDT")

    assert result["signal"] == "BUY"
    assert result["scenario"] == scenario
    assert result["evidence"] == evidence
    assert result["source"] == "Binance Spot public trade"
    assert result["live_verified"] is True



def test_homepage_signal_status_and_cache_ttl_shorten_for_partial_or_unavailable(monkeypatch):
    symbols = ("BTCUSDT", "ETHUSDT", "BNBUSDT", "XRPUSDT", "SOLUSDT")
    monkeypatch.setattr(main, "HOMEPAGE_SIGNAL_SYMBOLS", symbols)

    def unavailable(symbol):
        return {
            "symbol": symbol, "signal": "HOLD", "research_status": "unavailable",
            "price": None, "quote_currency": "USDT", "live_verified": False,
            "source_timestamp": None, "generated_at": datetime.now(timezone.utc).isoformat(),
            "data_quality": {"reasons": ["Provider unavailable."]},
        }

    monkeypatch.setattr(main, "_homepage_signal_for_symbol", unavailable)
    monkeypatch.setattr(main, "_homepage_signal_cache", {"cached_at": 0.0, "report": None})
    unavailable_response = client.get("/api/v1/analysis/homepage-signals")
    assert unavailable_response.status_code == 200
    assert unavailable_response.json()["status"] == "unavailable"
    assert unavailable_response.json()["cache_ttl_seconds"] == 15

    def partial(symbol):
        if symbol == "BTCUSDT":
            return unavailable(symbol)
        return {
            "symbol": symbol, "signal": "HOLD", "research_status": "no_opportunity",
            "price": None, "quote_currency": "USDT", "live_verified": False,
            "source_timestamp": None, "generated_at": datetime.now(timezone.utc).isoformat(),
            "data_quality": {"reasons": ["No eligible directional setup."]},
        }

    monkeypatch.setattr(main, "_homepage_signal_for_symbol", partial)
    monkeypatch.setattr(main, "_homepage_signal_cache", {"cached_at": 0.0, "report": None})
    partial_response = client.get("/api/v1/analysis/homepage-signals")
    assert partial_response.status_code == 200
    assert partial_response.json()["status"] == "partial"
    assert partial_response.json()["cache_ttl_seconds"] == 60



def test_homepage_unavailable_cache_expires_after_its_short_ttl(monkeypatch):
    from types import SimpleNamespace

    calls = []
    monkeypatch.setattr(main, "time", SimpleNamespace(monotonic=lambda: 100.0))
    monkeypatch.setattr(main, "_homepage_signal_lock", main.threading.Lock())
    monkeypatch.setattr(main, "_homepage_signal_cache", {
        "cached_at": 80.0,
        "report": {
            "cache_ttl_seconds": 15,
            "report_type": "homepage_multi_coin_signals",
            "status": "unavailable",
            "results": [],
        },
    })

    def fake_signal(symbol):
        calls.append(symbol)
        return {
            "symbol": symbol, "signal": "HOLD", "research_status": "no_opportunity",
            "price": None, "quote_currency": "USDT", "live_verified": False,
            "source_timestamp": None, "generated_at": datetime.now(timezone.utc).isoformat(),
            "data_quality": {"reasons": ["No eligible setup."]},
        }

    monkeypatch.setattr(main, "_homepage_signal_for_symbol", fake_signal)
    response = client.get("/api/v1/analysis/homepage-signals")

    assert response.status_code == 200
    assert response.json()["cache_status"] == "fresh"
    assert len(calls) == 5



def test_homepage_manual_refresh_bypasses_cache_after_cooldown(monkeypatch):
    from types import SimpleNamespace

    clock = [100.0]
    calls = []

    def fake_signal(symbol):
        calls.append(symbol)
        return {
            "symbol": symbol, "signal": "HOLD", "research_status": "no_opportunity",
            "price": None, "quote_currency": "USDT", "live_verified": False,
            "source_timestamp": None, "generated_at": datetime.now(timezone.utc).isoformat(),
            "data_quality": {"reasons": ["No eligible directional setup."]},
        }

    monkeypatch.setattr(main, "time", SimpleNamespace(monotonic=lambda: clock[0]))
    monkeypatch.setattr(main, "_homepage_signal_lock", main.threading.Lock())
    monkeypatch.setattr(main, "_homepage_signal_cache", {"cached_at": 0.0, "report": None})
    monkeypatch.setattr(main, "_homepage_signal_for_symbol", fake_signal)

    first = client.get("/api/v1/analysis/homepage-signals")
    assert first.status_code == 200
    assert first.json()["cache_status"] == "fresh"
    assert len(calls) == 5

    immediate_force = client.get("/api/v1/analysis/homepage-signals?force_refresh=true")
    assert immediate_force.status_code == 200
    assert immediate_force.json()["cache_status"] == "cached"
    assert len(calls) == 5

    clock[0] += main.HOMEPAGE_SIGNAL_FORCE_REFRESH_COOLDOWN_SECONDS + 1
    forced = client.get("/api/v1/analysis/homepage-signals?force_refresh=true")
    assert forced.status_code == 200
    assert forced.json()["cache_status"] == "fresh"
    assert len(calls) == 10



def test_homepage_signal_serves_valid_cache_during_another_refresh(monkeypatch):
    from types import SimpleNamespace

    lock = main.threading.Lock()
    assert lock.acquire(blocking=False)
    monkeypatch.setattr(main, "_homepage_signal_lock", lock)
    monkeypatch.setattr(main, "time", SimpleNamespace(monotonic=lambda: 100.0))
    cached = {
        "report_type": "homepage_multi_coin_signals",
        "status": "completed",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "coverage": ["BTCUSDT"],
        "results": [{"symbol": "BTCUSDT", "signal": "HOLD", "research_status": "no_opportunity"}],
        "cache_ttl_seconds": 300,
    }
    monkeypatch.setattr(main, "_homepage_signal_cache", {"cached_at": 99.0, "report": cached})

    response = client.get("/api/v1/analysis/homepage-signals")

    assert response.status_code == 200
    assert response.json()["cache_status"] == "cached"
    assert response.json()["cache_age_seconds"] == 1.0
    assert response.json()["results"] == cached["results"]
    lock.release()
