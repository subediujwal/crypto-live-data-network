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


def test_market_screen_covers_every_eligible_market_and_ranks_by_quote_volume(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    main._BINANCE_SPOT_MARKET_SCREEN_CACHE.clear()
    monkeypatch.setattr(main.binance_adapter, "get_exchange_info", lambda: {
        "source": "Binance Spot public REST API",
        "source_url": "https://data-api.binance.vision/api/v3/exchangeInfo",
        "received_at": datetime.now(timezone.utc).isoformat(),
        "source_timestamp": None,
        "symbols": [
            {"symbol": "AAAUSDT", "baseAsset": "AAA", "quoteAsset": "USDT",
             "status": "TRADING", "isSpotTradingAllowed": True},
            {"symbol": "BBBUSDT", "baseAsset": "BBB", "quoteAsset": "USDT",
             "status": "TRADING", "isSpotTradingAllowed": True},
            {"symbol": "CCCUSDT", "baseAsset": "CCC", "quoteAsset": "USDT",
             "status": "TRADING", "isSpotTradingAllowed": True},
        ],
    })
    monkeypatch.setattr(main.binance_adapter, "get_all_24h_stats", lambda: {
        "source_url": "https://data-api.binance.vision/api/v3/ticker/24hr",
        "received_at": datetime.now(timezone.utc).isoformat(),
        "symbols": [
            {"symbol": "AAAUSDT", "quote_volume": "100", "last_price": "1",
             "price_change_percent": "1", "trade_count": 10,
             "data_status": "rolling_24h_statistics_unverified", "live_verified": False},
            {"symbol": "BBBUSDT", "quote_volume": "500", "last_price": "2",
             "price_change_percent": "-1", "trade_count": 20,
             "data_status": "rolling_24h_statistics_unverified", "live_verified": False},
        ],
    })
    response = client.get("/api/v1/scanner/binance-spot/screen")
    assert response.status_code == 200
    report = response.json()
    assert report["coverage"]["eligible_total"] == 3
    assert report["coverage"]["screened"] == 2
    assert report["coverage"]["ticker_unavailable"] == 1
    assert [row["symbol"] for row in report["ranked_markets"]] == ["BBBUSDT", "AAAUSDT"]
    assert report["unavailable_markets"][0]["symbol"] == "CCCUSDT"
    assert report["ranked_markets"][0]["live_verified"] is False


def test_research_batch_returns_resumable_cursor_and_per_symbol_results(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    monkeypatch.setattr(main, "get_binance_spot_market_screen", lambda: {
        "generated_at": "2026-12-25T12:00:00+00:00",
        "coverage": {"eligible_total": 4, "screened": 4},
        "ranked_markets": [{"symbol": f"COIN{i}USDT"} for i in range(4)],
    })
    calls = []
    def fake_signal(symbol):
        calls.append(symbol)
        return {"symbol": symbol, "signal": "HOLD", "execution_enabled": False, "data_quality": {"candle_coverage": "complete", "trade_reference": "fresh_verified"}}
    monkeypatch.setattr(main, "get_public_market_signal", fake_signal)
    response = client.get("/api/v1/scanner/binance-spot/research-batch?offset=1&batch_size=2&screen_generated_at=2026-12-25T12%3A00%3A00%2B00%3A00")
    assert response.status_code == 200
    report = response.json()
    assert calls == ["COIN1USDT", "COIN2USDT"]
    assert report["cursor"] == {
        "offset": 1, "next_offset": 3, "batch_size": 2,
        "total_ranked": 4, "finished": False,
    }
    assert report["coverage"]["detailed_analysis_complete_this_batch"] == 2
    assert all(row["status"] == "complete" for row in report["reports"])
    assert report["coverage"]["detailed_analysis_remaining_after_batch"] == 1
    assert report["reports"][0]["report"]["signal"] == "HOLD"


def test_research_batch_marks_provider_failures_unavailable_and_bounds_batch(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    monkeypatch.setattr(main, "get_binance_spot_market_screen", lambda: {
        "generated_at": "2026-12-25T12:00:00+00:00",
        "coverage": {"eligible_total": 5, "screened": 5},
        "ranked_markets": [{"symbol": f"COIN{i}USDT"} for i in range(5)],
    })
    def fail_signal(symbol):
        raise main.HTTPException(status_code=503, detail="provider unavailable")
    monkeypatch.setattr(main, "get_public_market_signal", fail_signal)
    response = client.get("/api/v1/scanner/binance-spot/research-batch?offset=0&batch_size=3&screen_generated_at=2026-12-25T12%3A00%3A00%2B00%3A00")
    assert response.status_code == 200
    report = response.json()
    assert len(report["unavailable"]) == 3
    assert report["coverage"]["detailed_analysis_unavailable_this_batch"] == 3
    assert report["cursor"]["next_offset"] == 3
    assert report["cursor"]["finished"] is False
    route = next(route for route in main.app.routes if getattr(route, "path", None) == "/api/v1/scanner/binance-spot/research-batch")
    batch_size_param = next(param for param in route.dependant.query_params if param.name == "batch_size")
    assert batch_size_param.field_info.le == 3


def test_research_batch_rejects_cursor_from_a_different_screen_snapshot(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    monkeypatch.setattr(main, "get_binance_spot_market_screen", lambda: {
        "generated_at": "2026-12-25T12:00:00+00:00",
        "coverage": {"eligible_total": 1, "screened": 1},
        "ranked_markets": [{"symbol": "BTCUSDT"}],
    })
    response = client.get(
        "/api/v1/scanner/binance-spot/research-batch?offset=0&batch_size=1"
        "&screen_generated_at=2026-12-25T11%3A00%3A00%2B00%3A00"
    )
    assert response.status_code == 409
    assert response.json()["detail"]["data_status"] == "cursor_snapshot_mismatch"
    missing_token = client.get("/api/v1/scanner/binance-spot/research-batch?offset=0&batch_size=1")
    assert missing_token.status_code == 422
    with pytest.raises(main.HTTPException) as out_of_range:
        main.get_binance_spot_research_batch(
            offset=2, batch_size=1, screen_generated_at="2026-12-25T12:00:00+00:00"
        )
    assert out_of_range.value.status_code == 422




def test_research_batch_stops_after_first_provider_restriction(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    monkeypatch.setattr(main, "get_binance_spot_market_screen", lambda: {
        "generated_at": "2026-12-25T12:00:00+00:00",
        "coverage": {"eligible_total": 2, "screened": 2},
        "ranked_markets": [{"symbol": "BTCUSDT"}, {"symbol": "ETHUSDT"}],
    })
    calls = []
    def restricted_signal(symbol):
        calls.append(symbol)
        raise main.HTTPException(
            status_code=503,
            detail={"source": "binance", "error": "rate limited", "upstream_status": 429, "retry_after": "30"},
            headers={"Retry-After": "30"},
        )
    monkeypatch.setattr(main, "get_public_market_signal", restricted_signal)
    response = client.get(
        "/api/v1/scanner/binance-spot/research-batch?offset=0&batch_size=2"
        "&screen_generated_at=2026-12-25T12%3A00%3A00%2B00%3A00"
    )
    assert response.status_code == 200
    report = response.json()
    assert calls == ["BTCUSDT"]
    assert report["provider_restricted"] is True
    assert report["cursor"]["next_offset"] == 0
    assert report["cursor"]["finished"] is False
    assert [row["symbol"] for row in report["unavailable"]] == ["BTCUSDT", "ETHUSDT"]
    assert report["unavailable"][1]["reason"] == "not_attempted_after_provider_restriction"
    assert report["retry_after_seconds"] == 30
def test_research_batch_surfaces_binance_restriction_and_retry_after(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    monkeypatch.setattr(main, "get_binance_spot_market_screen", lambda: {
        "generated_at": "2026-12-25T12:00:00+00:00",
        "coverage": {"eligible_total": 1, "screened": 1},
        "ranked_markets": [{"symbol": "BTCUSDT"}],
    })
    def restricted_signal(symbol):
        raise main.HTTPException(
            status_code=503,
            detail={"source":"binance","error":"rate limited","upstream_status":429,"retry_after":"45"},
            headers={"Retry-After":"45"},
        )
    monkeypatch.setattr(main, "get_public_market_signal", restricted_signal)
    response = client.get(
        "/api/v1/scanner/binance-spot/research-batch?offset=0&batch_size=1"
        "&screen_generated_at=2026-12-25T12%3A00%3A00%2B00%3A00"
    )
    assert response.status_code == 200
    report = response.json()
    assert report["provider_restricted"] is True
    assert report["retry_after_seconds"] == 45
    assert report["unavailable"][0]["upstream_status"] == 429
    assert report["cursor"]["next_offset"] == 0
    assert report["cursor"]["finished"] is False
