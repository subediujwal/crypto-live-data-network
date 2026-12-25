from datetime import datetime, timedelta, timezone

import pytest

from app.analysis.candles import continuity_error, epoch_milliseconds, interval_config, ohlc_error

HOUR_MS = 3_600_000
START = datetime(2026, 12, 25, 0, 0, tzinfo=timezone.utc)


def candle(hour, *, close_offset_ms=-1, **overrides):
    opened = START + timedelta(hours=hour)
    closed = opened + timedelta(hours=1, milliseconds=close_offset_ms)
    value = 100 + hour
    return {
        "open_time": opened.isoformat(),
        "close_time": closed.isoformat(),
        "open": value - 0.5,
        "high": value + 1,
        "low": value - 1,
        "close": value,
        "volume": 10,
        **overrides,
    }


def test_contiguous_hourly_series_and_binance_inclusive_close_pass():
    assert continuity_error(
        [candle(0), candle(1), candle(2)], HOUR_MS, require_close_time=True
    ) is None
    assert ohlc_error([candle(0), candle(1)]) is None


@pytest.mark.parametrize("hours", [(0, 2, 3), (0, 1, 3), (0, 1, 2, 5)])
def test_gaps_anywhere_in_the_candle_window_are_rejected(hours):
    assert "missing intervals" in continuity_error(
        [candle(hour) for hour in hours], HOUR_MS, require_close_time=True
    )


@pytest.mark.parametrize("hours", [(0, 0, 1), (0, 2, 1)])
def test_duplicate_or_out_of_order_candles_are_rejected(hours):
    assert continuity_error([candle(hour) for hour in hours], HOUR_MS)


def test_misaligned_open_time_is_rejected():
    bad = candle(1)
    bad["open_time"] = (START + timedelta(hours=1, milliseconds=1)).isoformat()
    assert "does not align" in continuity_error([bad], HOUR_MS, require_close_time=True)


def test_inclusive_close_time_must_be_open_plus_interval_minus_one_millisecond():
    bad = candle(1, close_offset_ms=0)
    assert "close time does not match" in continuity_error(
        [bad], HOUR_MS, require_close_time=True, close_time_inclusive=True
    )


def test_missing_or_timezone_naive_timestamps_are_rejected():
    assert "missing or invalid open time" in continuity_error([{}], HOUR_MS)
    assert "no timezone" in continuity_error(
        [{"open_time": "2026-12-25T00:00:00"}], HOUR_MS
    )
    assert "missing or invalid close time" in continuity_error(
        [{"open_time": START.isoformat()}], HOUR_MS, require_close_time=True
    )


def test_empty_series_and_invalid_interval_are_rejected():
    assert "non-empty list" in continuity_error([], HOUR_MS)
    assert "positive integer" in continuity_error([candle(0)], 0)
    assert "positive integer" in continuity_error([candle(0)], True)


def test_invalid_ohlc_bounds_are_rejected():
    bad_high = candle(0, high=50)
    bad_low = candle(0, low=150)
    assert "inconsistent high/low" in ohlc_error([bad_high])
    assert "inconsistent high/low" in ohlc_error([bad_low])


@pytest.mark.parametrize("field,value", [("open", 0), ("close", float("nan")), ("volume", -1)])
def test_non_positive_or_non_finite_ohlcv_values_are_rejected(field, value):
    assert ohlc_error([candle(0, **{field: value})])


def test_non_object_candle_is_rejected():
    assert "not an object" in continuity_error([None], HOUR_MS)
    assert "not an object" in ohlc_error([None])


def test_epoch_milliseconds_preserves_inclusive_millisecond_boundaries():
    instant = START + timedelta(hours=1, milliseconds=999)
    assert epoch_milliseconds(instant) == int(instant.timestamp()) * 1000 + 999


@pytest.mark.parametrize("field", ["open", "high", "low", "close", "volume"])
@pytest.mark.parametrize("value", [True, False])
def test_boolean_ohlcv_values_are_rejected_instead_of_coerced_to_numbers(field, value):
    assert "boolean OHLCV" in ohlc_error([candle(0, **{field: value})])


def test_fixed_interval_configuration_includes_utc_aligned_weekly_offset():
    assert interval_config("1h") == (3_600_000, 0)
    assert interval_config("1w") == (604_800_000, 345_600_000)


def test_calendar_month_interval_is_rejected_until_calendar_boundaries_are_supported():
    with pytest.raises(ValueError, match="Calendar-month"):
        interval_config("1M")


def test_weekly_candle_alignment_uses_monday_utc_offset():
    weekly_ms, offset_ms = interval_config("1w")
    monday = datetime(2026, 12, 21, tzinfo=timezone.utc)
    assert epoch_milliseconds(monday) % weekly_ms == offset_ms
    weekly_candle = {
        "open_time": monday.isoformat(),
        "close_time": (monday + timedelta(days=7) - timedelta(milliseconds=1)).isoformat(),
    }
    assert continuity_error(
        [weekly_candle], weekly_ms, require_close_time=True,
        close_time_inclusive=True, alignment_offset_ms=offset_ms,
    ) is None
