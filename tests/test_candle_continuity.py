from datetime import datetime, timedelta, timezone

import pytest

from app.analysis.candles import continuity_error

HOUR_MS = 3_600_000
START = datetime(2026, 1, 1, tzinfo=timezone.utc)


def series(*hours):
    return [{"open_time": (START + timedelta(hours=h)).isoformat()} for h in hours]


def closed_series(*hours, close_offset_ms=-1):
    return [
        {
            "open_time": (START + timedelta(hours=h)).isoformat(),
            "close_time": (START + timedelta(hours=h + 1, milliseconds=close_offset_ms)).isoformat(),
        }
        for h in hours
    ]


@pytest.mark.parametrize("interval_ms,step", [(HOUR_MS, 1), (4 * HOUR_MS, 4), (24 * HOUR_MS, 24)])
def test_contiguous_series_passes(interval_ms, step):
    assert continuity_error(series(*range(0, 40 * step, step)), interval_ms) is None


@pytest.mark.parametrize("hours", [
    (0, 2, 3, 4),        # gap after the first candle
    (0, 1, 3, 4),        # gap in the middle
    (0, 1, 2, 4),        # gap before the newest (forming) candle
    (0, 1, 2, 30),       # long gap at the end
])
def test_gaps_at_any_position_are_found(hours):
    assert "missing intervals" in continuity_error(series(*hours), HOUR_MS)


@pytest.mark.parametrize("hours", [(0, 0, 1), (0, 2, 1), (0, 0.5, 1)])
def test_duplicates_disorder_and_short_steps_are_found(hours):
    assert continuity_error(series(*hours), HOUR_MS)


def test_one_millisecond_off_is_not_contiguous():
    candles = series(0, 1)
    candles[1]["open_time"] = (START + timedelta(hours=1, milliseconds=1)).isoformat()
    assert continuity_error(candles, HOUR_MS)


@pytest.mark.parametrize("bad", [{}, {"open_time": None}, {"open_time": "soon"},
                                 {"open_time": "2026-01-01T00:00:00"}, None])
def test_unreadable_open_times_are_rejected(bad):
    assert continuity_error([bad], HOUR_MS)


def test_binance_inclusive_close_boundary_must_match_interval():
    candles = closed_series(0, 1)
    assert continuity_error(candles, HOUR_MS, require_close_time=True) is None
    candles[1]["close_time"] = (START + timedelta(hours=2)).isoformat()
    assert "close time does not match" in continuity_error(
        candles, HOUR_MS, require_close_time=True
    )


def test_bybit_exclusive_close_boundary_is_supported():
    candles = [
        {"open_time": START.isoformat(), "close_time": (START + timedelta(hours=1)).isoformat()},
        {"open_time": (START + timedelta(hours=1)).isoformat(),
         "close_time": (START + timedelta(hours=2)).isoformat()},
    ]
    assert continuity_error(
        candles, HOUR_MS, require_close_time=True, close_time_inclusive=False
    ) is None


def test_missing_close_time_is_rejected_when_required():
    assert "missing or invalid close time" in continuity_error(
        [{"open_time": START.isoformat()}], HOUR_MS, require_close_time=True
    )


def test_invalid_interval_is_rejected():
    assert continuity_error([], 0)
    assert continuity_error([], True)


def test_empty_or_non_list_candle_history_is_rejected():
    assert "non-empty list" in continuity_error([], HOUR_MS)
    assert "non-empty list" in continuity_error(None, HOUR_MS)


def test_misaligned_open_time_is_rejected():
    candles = closed_series(0, 1)
    candles[0]["open_time"] = (START + timedelta(milliseconds=1)).isoformat()
    candles[0]["close_time"] = (START + timedelta(hours=1)).isoformat()
    assert "does not align" in continuity_error(
        candles, HOUR_MS, require_close_time=True
    )
