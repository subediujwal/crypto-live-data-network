from datetime import datetime, timezone

import pytest

from app.analysis.universe_technical import analyze_universe_candidate


NOW = datetime(2026, 12, 26, 1, 0, tzinfo=timezone.utc)
INTERVALS = {"15m": 900_000, "1h": 3_600_000, "4h": 14_400_000, "1d": 86_400_000}


def stamp(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc).isoformat()


def timeframe_row(interval, *, trend="up"):
    interval_ms = INTERVALS[interval]
    server_ms = int(NOW.timestamp() * 1000)
    last_open = (server_ms // interval_ms - 1) * interval_ms
    first_open = last_open - 199 * interval_ms
    candles = []
    for index in range(200):
        close = 100 + index * 0.2 if trend == "up" else 150 - index * 0.2
        open_price = close - 0.05 if trend == "up" else close + 0.05
        candles.append({
            "open_time": stamp(first_open + index * interval_ms),
            "close_time": stamp(first_open + index * interval_ms + interval_ms - 1),
            "open": str(open_price),
            "high": str(max(open_price, close) + 0.5),
            "low": str(min(open_price, close) - 0.5),
            "close": str(close),
            "volume": "100",
            "is_closed": True,
        })
    return {
        "exchange": "binance",
        "symbol": "BTCUSDT",
        "timeframe": interval,
        "source": "Binance Spot",
        "source_url": "https://data-api.binance.vision/api/v3/klines",
        "received_at": NOW.isoformat(),
        "completion_time_reference": "exchange_server_time",
        "completion_time_timestamp": NOW.isoformat(),
        "source_timestamp": candles[-1]["close_time"],
        "candles": candles,
    }


def rows(trend="up"):
    return [timeframe_row(interval, trend=trend) for interval in ("15m", "1h", "4h", "1d")]


def run(data=None, **kwargs):
    kwargs.setdefault("quote_volume_24h", 10_000_000)
    kwargs.setdefault("benchmark_timeframes", rows())
    kwargs.setdefault("generated_at", NOW.isoformat())
    return analyze_universe_candidate(
        "BTCUSDT",
        rows() if data is None else data,
        asset={"id": "bitcoin-id", "name": "Bitcoin", "symbol": "BTC"},
        **kwargs,
    )


def test_four_timeframe_candidate_requires_btc_relative_strength_and_never_emits_trade_signal():
    result = run()

    assert result["status"] == "ranked"
    assert result["directional_research_bias"] == "bullish"
    assert result["signal"] == "HOLD"
    assert result["signal_eligible"] is False
    assert result["data_quality_score"] == 100
    assert 0 <= result["ranking_score"] <= 100
    for interval in ("15m", "1h", "4h", "1d"):
        metrics = result["timeframes"][interval]["analysis"]
        assert metrics["sample_size"] == 200
        assert metrics["ema_200"] > 0
        assert metrics["completed_candles_only"] is True
    assert result["scores"]["bullish"]["components"]["relative_strength_vs_btc"] == 50
    assert result["relative_strength_vs_btc"]["status"] == "complete"


def test_missing_daily_timeframe_returns_hold_with_exact_reason():
    result = run(rows()[:2])

    assert result["signal"] == "HOLD"
    assert result["status"] == "hold_data_quality"
    assert result["signal_eligible"] is False
    assert any("1d: required timeframe observation is missing" in reason
               for reason in result["hold_reasons"])


def test_incomplete_candle_fails_closed():
    data = rows()
    data[1]["candles"][-1]["is_closed"] = False
    result = run(data)

    assert result["signal"] == "HOLD"
    assert result["status"] == "hold_data_quality"
    assert any("incomplete or lacks confirmed closed status" in reason
               for reason in result["hold_reasons"])


def test_stale_receipt_time_fails_closed():
    data = rows()
    data[2]["received_at"] = stamp(int(NOW.timestamp() * 1000) - 90_000)
    result = run(data)

    assert result["status"] == "hold_data_quality"
    assert any("service receipt is stale" in reason for reason in result["hold_reasons"])


def test_wrong_exchange_or_mixed_venue_fails_closed():
    data = rows()
    data[3]["exchange"] = "bybit"
    result = run(data)

    assert result["status"] == "hold_data_quality"
    assert any("exchange must be Binance" in reason for reason in result["hold_reasons"])


def test_candle_gap_fails_closed():
    data = rows()
    interval_ms = INTERVALS["4h"]
    original = data[2]["candles"][10]
    original["open_time"] = stamp(int(datetime.fromisoformat(
        original["open_time"].replace("Z", "+00:00")
    ).timestamp() * 1000) + interval_ms)
    result = run(data)

    assert result["status"] == "hold_data_quality"
    assert any("misaligned or inconsistent interval boundaries" in reason
               or "gap, overlap or out-of-order" in reason
               for reason in result["hold_reasons"])


def test_invalid_ohlc_relationship_fails_closed():
    data = rows()
    data[0]["candles"][0]["high"] = "1"
    result = run(data)

    assert result["status"] == "hold_data_quality"
    assert any("inconsistent high/low bounds" in reason for reason in result["hold_reasons"])


def test_duplicate_timeframe_rows_are_ambiguous():
    data = rows()
    data.append(data[0])
    result = run(data)

    assert result["status"] == "hold_data_quality"
    assert any("duplicate timeframe observations are ambiguous" in reason
               for reason in result["hold_reasons"])


def test_insufficient_history_is_rejected():
    data = rows()
    data[0]["candles"] = data[0]["candles"][:199]
    result = run(data)

    assert result["status"] == "hold_data_quality"
    assert any("requires at least 200 candles" in reason for reason in result["hold_reasons"])


def test_invalid_or_below_threshold_quote_volume_returns_hold():
    data = rows()
    result = run(data, quote_volume_24h=500_000)

    assert result["status"] == "hold_data_quality"
    assert any("below the configured minimum" in reason for reason in result["hold_reasons"])

    invalid = analyze_universe_candidate(
        "BTCUSDT", rows(), quote_volume_24h="not-a-number",
        benchmark_timeframes=rows(), generated_at=NOW.isoformat(),
    )
    assert invalid["signal"] == "HOLD"
    assert any("positive finite venue-specific" in reason for reason in invalid["hold_reasons"])


def test_future_dated_timestamp_returns_hold():
    data = rows()
    data[0]["completion_time_timestamp"] = stamp(int(NOW.timestamp() * 1000) + 60_000)
    result = run(data)

    assert result["status"] == "hold_data_quality"
    assert any("exchange server-time reference is stale or future-dated"
               in reason for reason in result["hold_reasons"])


def test_flat_or_conflicting_evidence_does_not_force_direction():
    data = rows(trend="up")
    # Make one timeframe a strong downtrend while keeping all metadata consistent.
    data[3] = timeframe_row("1d", trend="down")
    result = run(data)

    assert result["signal"] == "HOLD"
    assert result["signal_eligible"] is False
    assert result["directional_research_bias"] in {"bullish", "neutral"}


def test_missing_btc_benchmark_fails_closed():
    result = run(benchmark_timeframes=[])
    assert result["status"] == "hold_data_quality"
    assert result["signal"] == "HOLD"
    assert any("BTC relative-strength comparison is incomplete" in reason for reason in result["hold_reasons"])
