from datetime import datetime, timezone, timedelta

import pytest

from app.analysis.futures_scalping import build_futures_scalping_report


def _iso(value):
    return value.isoformat()


def _snapshot(direction="LONG"):
    now = datetime.now(timezone.utc)
    intervals = {"1m": 60_000, "5m": 300_000, "15m": 900_000}
    timeframes = []
    for timeframe, step in intervals.items():
        end = int(now.timestamp() * 1000) - 10_000
        start = (end // step - 100) * step
        candles = []
        for index in range(100):
            open_ms = start + index * step
            base = 100 + index * (0.04 if direction == "LONG" else -0.04)
            if direction == "SHORT":
                base = 110 - index * 0.04
            close = base + (0.02 if direction == "LONG" else -0.02)
            candles.append({
                "open_time_ms": open_ms, "close_time_ms": open_ms + step - 1,
                "open": str(base), "high": str(max(base, close) + 0.05),
                "low": str(min(base, close) - 0.05), "close": str(close),
                "volume": "180" if index == 99 and timeframe == "1m" else "100",
            })
        timeframes.append({
            "timeframe": timeframe, "exchange": "binance_futures", "symbol": "BTCUSDT",
            "status": "available", "source": "Binance USD-M Futures public REST API",
            "source_timestamp": datetime.fromtimestamp(candles[-1]["close_time_ms"] / 1000, timezone.utc).isoformat(),
            "received_at": _iso(now - timedelta(seconds=2)),
            "finality_reference": "binance_server_time", "candles": candles,
        })
    return {
        "timeframes": timeframes,
        "recent_trade": {
            "exchange": "binance_futures", "symbol": "BTCUSDT", "status": "available",
            "price": "104" if direction == "LONG" else "106",
            "source_timestamp": _iso(now - timedelta(seconds=1)),
            "received_at": _iso(now),
        },
        "order_book": {
            "exchange": "binance_futures", "symbol": "BTCUSDT",
            "status": "available", "spread_bps": 2.0,
            "source_timestamp": _iso(now - timedelta(seconds=1)),
            "received_at": _iso(now),
        },
        "mark_funding": {
            "exchange": "binance_futures", "symbol": "BTCUSDT",
            "status": "available", "mark_price": "104" if direction == "LONG" else "106",
            "source_timestamp": _iso(now - timedelta(seconds=1)),
            "received_at": _iso(now),
        },
        "open_interest": {
            "exchange": "binance_futures", "symbol": "BTCUSDT",
            "status": "available", "source_timestamp": _iso(now - timedelta(seconds=1)),
            "received_at": _iso(now),
            "data": {"symbol": "BTCUSDT", "openInterest": "12345.6"},
        },
    }


def test_scalping_long_requires_aligned_futures_timeframes_and_fresh_market_data():
    report = build_futures_scalping_report("BTCUSDT", _snapshot("LONG"))
    assert report["signal"] == "LONG"
    assert report["scenario"]["status"] == "conditional"
    assert report["scenario"]["stop_loss"] < report["scenario"]["reference_price"]
    assert report["scenario"]["take_profit"][1] > report["scenario"]["take_profit"][0]
    assert report["execution_enabled"] is False
    assert report["is_trading_signal"] is False


def test_scalping_short_requires_aligned_futures_timeframes_and_fresh_market_data():
    report = build_futures_scalping_report("BTCUSDT", _snapshot("SHORT"))
    assert report["signal"] == "SHORT"
    assert report["scenario"]["stop_loss"] > report["scenario"]["reference_price"]
    assert report["scenario"]["take_profit"][1] < report["scenario"]["take_profit"][0]


def test_scalping_fails_closed_on_missing_timeframe():
    snapshot = _snapshot()
    snapshot["timeframes"] = [row for row in snapshot["timeframes"] if row["timeframe"] != "5m"]
    report = build_futures_scalping_report("BTCUSDT", snapshot)
    assert report["signal"] == "HOLD"
    assert report["scenario"] is None


def test_scalping_fails_closed_on_candle_gap():
    snapshot = _snapshot()
    candles = next(row for row in snapshot["timeframes"] if row["timeframe"] == "1m")["candles"]
    candles[50]["open_time_ms"] += 60_000
    candles[50]["close_time_ms"] += 60_000
    report = build_futures_scalping_report("BTCUSDT", snapshot)
    assert report["signal"] == "HOLD"
    assert any("candle_gap_or_duplicate" in reason for reason in report["data_quality"]["reasons"])



@pytest.mark.parametrize(
    ("timeframe", "shift_ms"),
    [("1m", 120_000), ("5m", 600_000), ("15m", 1_800_000)],
)
def test_scalping_rejects_completed_candles_older_than_one_interval_plus_tolerance(timeframe, shift_ms):
    snapshot = _snapshot()
    row = next(item for item in snapshot["timeframes"] if item["timeframe"] == timeframe)
    for candle in row["candles"]:
        candle["open_time_ms"] -= shift_ms
        candle["close_time_ms"] -= shift_ms
    row["source_timestamp"] = _iso(datetime.fromtimestamp(
        row["candles"][-1]["close_time_ms"] / 1000, timezone.utc
    ))

    report = build_futures_scalping_report("BTCUSDT", snapshot)

    assert report["signal"] == "HOLD"
    assert report["scenario"] is None
    quality = next(item for item in report["timeframes"] if item["timeframe"] == timeframe)
    assert quality["status"] == "unavailable"
    assert "freshness" in quality["reason"]

def test_scalping_fails_closed_on_stale_trade_and_bad_spread():
    snapshot = _snapshot()
    old = datetime.now(timezone.utc) - timedelta(minutes=2)
    snapshot["recent_trade"]["source_timestamp"] = _iso(old)
    snapshot["order_book"]["spread_bps"] = 30
    report = build_futures_scalping_report("BTCUSDT", snapshot)
    assert report["signal"] == "HOLD"
    assert report["current_market"]["price"] is None
    assert report["scenario"] is None


def test_scalping_requires_binance_server_time_finality_and_matching_symbol():
    snapshot = _snapshot()
    snapshot["timeframes"][0]["finality_reference"] = "local_clock"
    snapshot["timeframes"][1]["symbol"] = "ETHUSDT"
    report = build_futures_scalping_report("BTCUSDT", snapshot)
    assert report["signal"] == "HOLD"
    assert report["scenario"] is None


def test_scalping_rejects_invalid_symbol():
    with pytest.raises(ValueError):
        build_futures_scalping_report("BTCEUR", _snapshot())


def test_scalping_rejects_stale_receipt_even_when_book_and_mark_event_times_are_fresh():
    snapshot = _snapshot()
    old_receipt = datetime.now(timezone.utc) - timedelta(minutes=1)
    snapshot["order_book"]["received_at"] = _iso(old_receipt)
    snapshot["mark_funding"]["received_at"] = _iso(old_receipt)
    report = build_futures_scalping_report("BTCUSDT", snapshot)
    assert report["signal"] == "HOLD"
    assert report["scenario"] is None


def test_scalping_requires_fresh_same_symbol_open_interest():
    snapshot = _snapshot()
    snapshot["open_interest"]["data"]["symbol"] = "ETHUSDT"
    report = build_futures_scalping_report("BTCUSDT", snapshot)
    assert report["signal"] == "HOLD"
    assert report["scenario"] is None
    assert report["derivatives"]["open_interest"] is None
    assert any("open-interest" in reason for reason in report["data_quality"]["reasons"])


def test_scalping_rejects_stale_open_interest():
    snapshot = _snapshot()
    old = datetime.now(timezone.utc) - timedelta(minutes=2)
    snapshot["open_interest"]["source_timestamp"] = _iso(old)
    report = build_futures_scalping_report("BTCUSDT", snapshot)
    assert report["signal"] == "HOLD"
    assert report["scenario"] is None


def test_scalping_rejects_wrong_contract_mark_or_order_book():
    snapshot = _snapshot()
    snapshot["mark_funding"]["symbol"] = "ETHUSDT"
    report = build_futures_scalping_report("BTCUSDT", snapshot)
    assert report["signal"] == "HOLD"
    assert report["scenario"] is None

    snapshot = _snapshot()
    snapshot["order_book"]["exchange"] = "binance_spot"
    report = build_futures_scalping_report("BTCUSDT", snapshot)
    assert report["signal"] == "HOLD"
    assert report["scenario"] is None


def test_scalping_rejects_open_interest_from_wrong_venue():
    snapshot = _snapshot()
    snapshot["open_interest"]["exchange"] = "binance_spot"
    report = build_futures_scalping_report("BTCUSDT", snapshot)
    assert report["signal"] == "HOLD"
    assert report["scenario"] is None
    assert report["derivatives"]["open_interest"] is None


def test_scalping_report_preserves_provider_restriction_without_fallback():
    snapshot = _snapshot()
    snapshot["provider_errors"] = [{
        "component": "order_book", "message": "Region restricted",
        "upstream_status": 451, "retry_after": None,
    }]
    snapshot["order_book"]["status"] = "unavailable"
    report = build_futures_scalping_report("BTCUSDT", snapshot)
    assert report["signal"] == "HOLD"
    assert report["data_quality"]["provider_errors"][0]["upstream_status"] == 451
    assert any("region-restricted" in reason for reason in report["data_quality"]["reasons"])
