"""Candle series continuity checks for fixed-length intervals."""
from __future__ import annotations

from datetime import datetime, timedelta


def continuity_error(
    candles,
    interval_ms: int,
    *,
    require_close_time: bool = False,
    close_time_inclusive: bool = True,
) -> str | None:
    """Return why a candle series is not contiguous or interval-consistent.

    Open times must be timezone-aware and exactly one interval apart. When
    requested, each close time must match the interval's expected end. Binance
    close times are inclusive (open + interval - 1 ms); Bybit close times in
    this application are represented as the exclusive interval boundary.
    """
    if isinstance(interval_ms, bool) or not isinstance(interval_ms, int) or interval_ms <= 0:
        return "The candle interval must be a positive integer number of milliseconds."
    if not isinstance(candles, list) or not candles:
        return "Candle history must be a non-empty list."
    if not isinstance(close_time_inclusive, bool):
        return "The candle close-time convention must be explicitly boolean."
    step = timedelta(milliseconds=interval_ms)
    expected_close_delta = step - timedelta(milliseconds=1) if close_time_inclusive else step
    previous = None
    for candle in candles:
        if not isinstance(candle, dict):
            return "A candle record is not an object."
        try:
            opened = datetime.fromisoformat(candle["open_time"])
        except (KeyError, TypeError, ValueError):
            return "A candle has a missing or invalid open time."
        if opened.utcoffset() is None:
            return "A candle open time has no timezone."
        opened_ms = int(opened.timestamp() * 1000)
        if opened_ms % interval_ms != 0:
            return "A candle open time does not align with the requested interval."
        if require_close_time:
            try:
                closed = datetime.fromisoformat(candle["close_time"])
            except (KeyError, TypeError, ValueError):
                return "A candle has a missing or invalid close time."
            if closed.utcoffset() is None:
                return "A candle close time has no timezone."
            if closed - opened != expected_close_delta:
                return "A candle close time does not match its requested interval."
        if previous is not None and opened - previous != step:
            if opened - previous > step:
                return f"Candle history is missing intervals after {previous.isoformat()}."
            return f"Candle history is duplicated or out of order at {opened.isoformat()}."
        previous = opened
    return None
