from datetime import datetime, timedelta, timezone

import pytest

from app.analysis.candles import continuity_error, interval_config


START = datetime(2026, 1, 5, tzinfo=timezone.utc)
HOUR_MS = 3_600_000


def candle(opened, interval_ms=HOUR_MS, inclusive=True):
    close_delta = timedelta(milliseconds=interval_ms - 1 if inclusive else interval_ms)
    return {
        "open_time": opened.isoformat(),
        "close_time": (opened + close_delta).isoformat(),
    }


def test_fixed_interval_configuration_includes_utc_aligned_weekly_offset():
    assert interval_config("1h") == (HOUR_MS, 0)
    assert interval_config("1w") == (604_800_000, 345_600_000)


def test_calendar_month_interval_is_rejected_until_calendar_boundaries_are_supported():
    with pytest.raises(ValueError, match="calendar-month"):
        interval_config("1M")


def test_contiguous_binance_inclusive_candles_pass():
    rows = [candle(START + timedelta(hours=index)) for index in range(60)]
    assert continuity_error(rows, HOUR_MS) is None


def test_contiguous_bybit_exclusive_candles_pass():
    rows = [candle(START + timedelta(hours=index), inclusive=False) for index in range(60)]
    assert continuity_error(rows, HOUR_MS, close_time_inclusive=False) is None


@pytest.mark.parametrize("hours", [(0, 2, 3), (0, 1, 3), (0, 0, 1), (2, 1, 0)])
def test_gaps_duplicates_and_out_of_order_candles_fail(hours):
    rows = [candle(START + timedelta(hours=value)) for value in hours]
    assert continuity_error(rows, HOUR_MS)


def test_open_time_alignment_is_checked():
    rows = [candle(START + timedelta(milliseconds=1))]
    assert "does not align" in continuity_error(rows, HOUR_MS)


def test_close_boundary_must_match_provider_convention():
    rows = [candle(START)]
    rows[0]["close_time"] = (START + timedelta(hours=1)).isoformat()
    assert "close time does not match" in continuity_error(rows, HOUR_MS)


def test_missing_timezone_or_close_time_is_rejected():
    assert "no timezone" in continuity_error(
        [{"open_time": "2026-01-05T00:00:00"}], HOUR_MS
    )
    assert "missing or invalid close time" in continuity_error(
        [{"open_time": START.isoformat()}], HOUR_MS
    )


def test_weekly_alignment_uses_monday_utc_boundary():
    monday = datetime(2026, 1, 5, tzinfo=timezone.utc)
    rows = [candle(monday, interval_ms=604_800_000)]
    assert continuity_error(
        rows, 604_800_000, alignment_offset_ms=345_600_000
    ) is None
