from app.analysis.relative_strength import calculate_relative_strength


def candles(closes, *, offset=0):
    return [
        {
            "close_time": f"2026-12-26T00:{index + offset:02d}:00+00:00",
            "close": str(value),
            "is_closed": True,
        }
        for index, value in enumerate(closes)
    ]


def bundle(interval, values):
    return {"timeframe": interval, "candles": candles(values)}


def test_coin_outperformance_uses_exactly_aligned_completed_closes():
    coin = [bundle("1h", [100, 105, 110])]
    btc = [bundle("1h", [100, 102, 104])]

    result = calculate_relative_strength(coin, btc, timeframes=("1h",), lookback=3)
    row = result["timeframes"]["1h"]

    assert result["status"] == "complete"
    assert row["status"] == "aligned"
    assert row["direction"] == "outperforming"
    assert row["relative_performance_pct"] > 0
    assert row["timestamp_alignment"] == "exact_close_time_intersection"


def test_misaligned_timestamps_are_not_interpolated():
    coin = [bundle("1h", [100, 105, 110])]
    btc = [{"timeframe": "1h", "candles": candles([100, 102, 104], offset=10)}]

    result = calculate_relative_strength(coin, btc, timeframes=("1h",))
    assert result["status"] == "unavailable"
    assert result["timeframes"]["1h"]["status"] == "unavailable"


def test_incomplete_candles_are_excluded():
    coin = [bundle("1h", [100, 105, 110])]
    btc = [bundle("1h", [100, 102, 104])]
    coin[0]["candles"][-1]["is_closed"] = False

    result = calculate_relative_strength(coin, btc, timeframes=("1h",))
    row = result["timeframes"]["1h"]
    assert result["status"] == "complete"
    assert row["aligned_candle_count"] == 2
    assert row["last_close_time"] == btc[0]["candles"][-2]["close_time"]


def test_missing_timeframe_is_reported_as_partial_not_zero_strength():
    result = calculate_relative_strength(
        [bundle("1h", [100, 105])],
        [bundle("1h", [100, 102])],
        timeframes=("15m", "1h"),
    )
    assert result["status"] == "partial"
    assert result["timeframes"]["15m"]["status"] == "unavailable"


def test_duplicate_timeframe_rows_fail_closed():
    coin = [bundle("1h", [100, 105]), bundle("1h", [100, 110])]
    btc = [bundle("1h", [100, 102])]
    result = calculate_relative_strength(coin, btc, timeframes=("1h",))
    assert result["status"] == "unavailable"


def test_invalid_prices_fail_closed():
    result = calculate_relative_strength(
        [bundle("1h", [100, 0])],
        [bundle("1h", [100, 102])],
        timeframes=("1h",),
    )
    assert result["status"] == "unavailable"
