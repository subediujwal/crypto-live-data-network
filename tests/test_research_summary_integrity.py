from datetime import datetime, timedelta, timezone

import pytest
from fastapi import HTTPException

from app import main
from app.analysis.candles import continuity_error, ohlc_error
from app.exchanges.binance import ExchangeDataError


@pytest.fixture(autouse=True)
def enable_mocked_research_provider(monkeypatch):
    monkeypatch.setattr(main, "BINANCE_DATA_ACCESS_ENABLED", True)
    monkeypatch.setattr(main, "BYBIT_DATA_ACCESS_ENABLED", False)


def _market(exchange, symbol, server_time, count=50):
    interval = timedelta(hours=1)
    candle_boundary = server_time.replace(minute=0, second=0, microsecond=0)
    start = candle_boundary - interval * count
    candles = []
    for index in range(count):
        opened = start + interval * index
        closed = opened + interval - timedelta(milliseconds=1) if exchange == "binance" else opened + interval
        candles.append({
            "open_time": opened.isoformat(),
            "close_time": closed.isoformat(),
            "open": str(100 + index),
            "high": str(102 + index),
            "low": str(99 + index),
            "close": str(101 + index),
            "volume": "10",
            "is_closed": closed <= server_time,
        })
    market = {
        "exchange": exchange,
        "symbol": symbol,
        "timeframe": "1h",
        "source": exchange + " public candles",
        "source_url": "https://example.invalid/candles",
        "received_at": datetime.now(timezone.utc).isoformat(),
        "timestamp_semantics": "Exchange server time determines completed candle status.",
        "data_status": "timestamped_candles",
        "live_verified": False,
        "candles": candles,
        "fallback": None,
    }
    if exchange == "binance":
        market.update({
            "completion_time_reference": "exchange_server_time",
            "completion_time_timestamp": server_time.isoformat(),
        })
    else:
        market.update({
            "source_timestamp": server_time.isoformat(),
            "source_timestamp_ms": int(server_time.timestamp() * 1000),
            "source_age_ms": 100,
            "candle_count": len(candles),
        })
    return market


def _reset_research_cache():
    main._RESEARCH_SUMMARY_CANDLE_CACHE.clear()


def test_candle_validators_reject_gaps_and_invalid_ohlcv():
    server_time = datetime.now(timezone.utc)
    candles = _market("binance", "BTCUSDT", server_time)["candles"]
    assert continuity_error(
        candles, 3_600_000, require_close_time=True, close_time_inclusive=True,
    ) is None
    broken = [dict(item) for item in candles]
    broken.pop(20)
    assert "missing intervals" in continuity_error(
        broken, 3_600_000, require_close_time=True, close_time_inclusive=True,
    )
    invalid = [dict(item) for item in candles]
    invalid[0]["high"] = "1"
    assert "inconsistent high/low" in ohlc_error(invalid)


def test_research_summary_uses_binance_server_time_and_validates_candles(monkeypatch):
    _reset_research_cache()
    server_time = datetime(2026, 12, 25, 12, 0, tzinfo=timezone.utc)
    server_ms = int(server_time.timestamp() * 1000)
    seen = {}

    monkeypatch.setattr(main.binance_adapter, "get_server_time_ms", lambda: server_ms)

    def binance_klines(symbol, interval, limit, **kwargs):
        seen["server_time_ms"] = kwargs.get("server_time_ms")
        return _market("binance", symbol, server_time, limit)

    monkeypatch.setattr(main.binance_adapter, "get_klines", binance_klines)

    def no_trade(symbol):
        raise ExchangeDataError("Trade observation unavailable.")

    monkeypatch.setattr(main.binance_adapter, "get_recent_trade", no_trade)
    report = main.get_research_summary("BTCUSDT", interval="1h", limit=50)
    assert seen["server_time_ms"] == server_ms
    assert report["request"]["fallback_used"] is False
    assert report["candle_window"]["exchange"] == "binance"
    assert report["candle_window"]["completed_candles_only"] is True
    assert report["candle_window"]["analysis_candle_count"] == 50


def test_research_summary_falls_back_on_candle_integrity_failure(monkeypatch):
    monkeypatch.setattr(main, "BYBIT_DATA_ACCESS_ENABLED", True)
    _reset_research_cache()
    server_time = datetime(2026, 12, 25, 12, 0, tzinfo=timezone.utc)
    server_ms = int(server_time.timestamp() * 1000)
    primary = _market("binance", "ETHUSDT", server_time, 51)
    primary["candles"].pop(25)  # preserve requested count but create a real missing-hour gap
    calls = []

    monkeypatch.setattr(main.binance_adapter, "get_server_time_ms", lambda: server_ms)
    monkeypatch.setattr(main.binance_adapter, "get_klines", lambda *a, **k: primary)

    def bybit_klines(symbol, interval, limit, category="spot"):
        calls.append((symbol, interval, category))
        return _market("bybit", symbol, server_time, limit)

    monkeypatch.setattr(main.bybit_adapter, "get_klines", bybit_klines)

    def bybit_recent_trade(symbol, max_age_seconds=30, category="spot"):
        received = datetime.now(timezone.utc)
        event = received - timedelta(milliseconds=500)
        return {
            "exchange": "bybit", "symbol": symbol, "price": "100",
            "size": "1", "trade_id": "bybit-fresh-1", "side": "Buy",
            "source_timestamp": event.isoformat(), "received_at": received.isoformat(),
            "source_age_ms": 500,
            "freshness": {"age_ms": 500, "max_age_ms": max_age_seconds * 1000},
            "data_status": "verified_recent_trade", "live_verified": True,
            "category": category,
        }

    monkeypatch.setattr(main.bybit_adapter, "get_recent_trade", bybit_recent_trade)
    report = main.get_research_summary("ETHUSDT", interval="1h", limit=50)
    assert calls == [("ETHUSDT", "1h", "spot")]
    assert report["request"]["fallback_used"] is True
    assert report["candle_window"]["exchange"] == "bybit"
    assert "continuity validation failed" in report["candle_window"]["fallback"]["reason"]
    assert report["candle_window"]["completed_candles_only"] is True
    assert report["market_observation"]["exchange"] == "bybit"
    assert report["market_observation"]["live_verified"] is True
    assert report["data_quality"]["recent_trade_source"] == "bybit"
    assert report["data_quality"]["recent_trade_live_verified"] is True


def test_candle_validators_reject_naive_timestamps_and_wrong_close_convention():
    server_time = datetime(2026, 12, 25, 12, 0, tzinfo=timezone.utc)
    candles = _market("binance", "BTCUSDT", server_time)["candles"]
    naive = [dict(item) for item in candles]
    naive[0]["open_time"] = "2026-12-23T10:00:00"
    assert "timezone-naive" in continuity_error(
        naive, 3_600_000, require_close_time=True, close_time_inclusive=True,
    )
    wrong_close = [dict(item) for item in candles]
    wrong_close[0]["close_time"] = (
        datetime.fromisoformat(wrong_close[0]["open_time"]) + timedelta(hours=1)
    ).isoformat()
    assert "close time does not match" in continuity_error(
        wrong_close, 3_600_000, require_close_time=True, close_time_inclusive=True,
    )
    negative_volume = [dict(item) for item in candles]
    negative_volume[0]["volume"] = "-1"
    assert "negative volume" in ohlc_error(negative_volume)


def test_research_summary_rejects_stale_completed_candles_from_both_venues(monkeypatch):
    monkeypatch.setattr(main, "BYBIT_DATA_ACCESS_ENABLED", True)
    _reset_research_cache()
    server_time = datetime(2026, 12, 25, 12, 0, tzinfo=timezone.utc)
    server_ms = int(server_time.timestamp() * 1000)
    primary = _market("binance", "XRPUSDT", server_time, 50)
    fallback = _market("bybit", "XRPUSDT", server_time, 50)
    for market in (primary, fallback):
        for candle in market["candles"]:
            opened = datetime.fromisoformat(candle["open_time"]) - timedelta(hours=2)
            closed = datetime.fromisoformat(candle["close_time"]) - timedelta(hours=2)
            candle["open_time"] = opened.isoformat()
            candle["close_time"] = closed.isoformat()

    monkeypatch.setattr(main.binance_adapter, "get_server_time_ms", lambda: server_ms)
    monkeypatch.setattr(main.binance_adapter, "get_klines", lambda *a, **k: primary)
    monkeypatch.setattr(main.bybit_adapter, "get_klines", lambda *a, **k: fallback)

    with pytest.raises(HTTPException) as caught:
        main.get_research_summary("XRPUSDT", interval="1h", limit=50)
    assert caught.value.status_code == 502
    assert "stale or future-dated" in caught.value.detail["binance"]["error"]
    assert "stale or future-dated" in caught.value.detail["bybit"]["error"]


def test_research_summary_rejects_future_dated_binance_candles(monkeypatch):
    monkeypatch.setattr(main, "BYBIT_DATA_ACCESS_ENABLED", True)
    _reset_research_cache()
    server_time = datetime.now(timezone.utc)
    server_ms = int(server_time.timestamp() * 1000)
    future_primary = _market("binance", "BNBUSDT", server_time, 50)
    for candle in future_primary["candles"]:
        candle["open_time"] = (
            datetime.fromisoformat(candle["open_time"]) + timedelta(hours=2)
        ).isoformat()
        candle["close_time"] = (
            datetime.fromisoformat(candle["close_time"]) + timedelta(hours=2)
        ).isoformat()
        candle["is_closed"] = datetime.fromisoformat(candle["close_time"]) < server_time
    valid_fallback = _market("bybit", "BNBUSDT", server_time, 50)
    monkeypatch.setattr(main.binance_adapter, "get_server_time_ms", lambda: server_ms)
    monkeypatch.setattr(main.binance_adapter, "get_klines", lambda *a, **k: future_primary)
    monkeypatch.setattr(
        main.bybit_adapter, "get_klines",
        lambda symbol, interval, limit, category="spot": valid_fallback,
    )
    received = datetime.now(timezone.utc)
    event = received - timedelta(milliseconds=200)
    monkeypatch.setattr(
        main.bybit_adapter, "get_recent_trade",
        lambda symbol, max_age_seconds=30, category="spot": {
            "exchange": "bybit", "symbol": symbol, "price": "100", "size": "1",
            "source_timestamp": event.isoformat(), "received_at": received.isoformat(),
            "source_age_ms": 200, "data_status": "verified_recent_trade",
            "live_verified": True, "category": category,
        },
    )
    report = main.get_research_summary("BNBUSDT", interval="1h", limit=50)
    assert report["request"]["fallback_used"] is True
    assert "future-dated candle open" in report["candle_window"]["fallback"]["reason"]
    assert report["candle_window"]["exchange"] == "bybit"


def test_research_summary_does_not_fallback_to_bybit_when_provider_access_is_disabled(monkeypatch):
    _reset_research_cache()
    monkeypatch.setattr(main, "BYBIT_DATA_ACCESS_ENABLED", False)
    monkeypatch.setattr(main.binance_adapter, "get_server_time_ms", lambda: 1_800_000_000_000)
    monkeypatch.setattr(main.binance_adapter, "get_klines", lambda *a, **k: (_ for _ in ()).throw(
        ExchangeDataError("Binance IP ban", status_code=418, retry_after="120")
    ))
    monkeypatch.setattr(main.bybit_adapter, "get_klines", lambda *a, **k: (_ for _ in ()).throw(
        AssertionError("Bybit must not be called while provider access is disabled.")
    ))

    with pytest.raises(HTTPException) as caught:
        main.get_research_summary("BTCUSDT", interval="1h", limit=50)

    assert caught.value.status_code == 418
    assert caught.value.headers["Retry-After"] == "120"
    assert caught.value.detail["fallback_attempted"] is False
    assert caught.value.detail["source"] == "binance"
    assert caught.value.detail["upstream_status"] == 418
    assert caught.value.detail["data_status"] == "unavailable"


def test_research_summary_fails_closed_when_binance_access_is_disabled(monkeypatch):
    _reset_research_cache()
    monkeypatch.setattr(main, "BINANCE_DATA_ACCESS_ENABLED", False)

    def should_not_fetch(*args, **kwargs):
        raise AssertionError("Disabled Binance access must not contact the provider.")

    monkeypatch.setattr(main.binance_adapter, "get_server_time_ms", should_not_fetch)
    monkeypatch.setattr(main.binance_adapter, "get_klines", should_not_fetch)
    monkeypatch.setattr(main.binance_adapter, "get_recent_trade", should_not_fetch)

    with pytest.raises(HTTPException) as caught:
        main.get_research_summary("BTCUSDT", interval="1h", limit=50)

    assert caught.value.status_code == 503
    assert caught.value.detail["provider_access_enabled"] is False
    assert caught.value.detail["policy_gate"] == "provider_terms_review"


@pytest.mark.parametrize(
    "server_time",
    [
        datetime(2026, 12, 25, 12, 59, 59, 999000, tzinfo=timezone.utc),
        datetime(2026, 12, 25, 12, 59, 59, 998000, tzinfo=timezone.utc),
    ],
    ids=["close-equals-server-time", "close-after-server-time"],
)
def test_research_summary_excludes_still_forming_last_binance_candle(monkeypatch, server_time):
    _reset_research_cache()
    monkeypatch.setattr(main, "BYBIT_DATA_ACCESS_ENABLED", False)
    server_ms = int(server_time.timestamp() * 1000)
    market = _market("binance", "BTCUSDT", server_time, 50)
    # Binance candle close timestamps are inclusive. At equality, the candle
    # is not final until exchange server time has advanced beyond close_time.
    market["candles"][-1]["is_closed"] = (
        datetime.fromisoformat(market["candles"][-1]["close_time"]) < server_time
    )
    monkeypatch.setattr(main.binance_adapter, "get_server_time_ms", lambda: server_ms)
    monkeypatch.setattr(main.binance_adapter, "get_klines", lambda *args, **kwargs: market)
    monkeypatch.setattr(
        main.binance_adapter,
        "get_recent_trade",
        lambda *args, **kwargs: (_ for _ in ()).throw(ExchangeDataError("Trade unavailable.")),
    )

    report = main.get_research_summary("BTCUSDT", interval="1h", limit=50)

    assert report["candle_window"]["completed_candles_only"] is True
    assert report["candle_window"]["analysis_candle_count"] == 49
    assert report["candle_window"]["candles"][-1]["is_closed"] is True
