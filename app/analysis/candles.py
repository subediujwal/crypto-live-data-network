"""Candle-series integrity checks for fixed-length exchange intervals."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from math import isfinite


_EPOCH_UTC = datetime(1970, 1, 1, tzinfo=timezone.utc)


def parse_utc_time(value):
    """Return a timezone-aware UTC datetime or None."""
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.utcoffset() is None:
        return None
    return parsed.astimezone(timezone.utc)


def epoch_milliseconds(value: datetime) -> int:
    """Convert a timezone-aware datetime to integer Unix milliseconds exactly."""
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ValueError("Datetime must be timezone-aware.")
    delta = value.astimezone(timezone.utc) - _EPOCH_UTC
    return delta.days * 86_400_000 + delta.seconds * 1_000 + delta.microseconds // 1_000


def continuity_error(
    candles,
    interval_ms: int,
    *,
    require_close_time: bool = False,
    close_time_inclusive: bool = True,
    alignment_offset_ms: int = 0,
) -> str | None:
    """Return why a candle series is not contiguous or interval-consistent."""
    if isinstance(interval_ms, bool) or not isinstance(interval_ms, int) or interval_ms <= 0:
        return "The candle interval must be a positive integer number of milliseconds."
    if not isinstance(candles, list) or not candles:
        return "Candle history must be a non-empty list."
    if not isinstance(close_time_inclusive, bool):
        return "The candle close-time convention must be explicitly boolean."
    if isinstance(alignment_offset_ms, bool) or not isinstance(alignment_offset_ms, int):
        return "The candle alignment offset must be an integer number of milliseconds."
    if not 0 <= alignment_offset_ms < interval_ms:
        return "The candle alignment offset must be within the interval."
    step = timedelta(milliseconds=interval_ms)
    expected_close_delta = step - timedelta(milliseconds=1) if close_time_inclusive else step
    previous = None
    for candle in candles:
        if not isinstance(candle, dict):
            return "A candle record is not an object."
        opened = parse_utc_time(candle.get("open_time"))
        if opened is None:
            return "A candle has a missing, invalid or timezone-naive open time."
        opened_ms = epoch_milliseconds(opened)
        if (opened_ms - alignment_offset_ms) % interval_ms != 0:
            return "A candle open time does not align to the requested interval."
        if require_close_time:
            closed = parse_utc_time(candle.get("close_time"))
            if closed is None:
                return "A candle has a missing, invalid or timezone-naive close time."
            if closed - opened != expected_close_delta:
                return "A candle close time does not match its requested interval."
        if previous is not None and opened - previous != step:
            if opened - previous > step:
                return f"Candle history is missing intervals after {previous.isoformat()}."
            return f"Candle history is duplicated or out of order at {opened.isoformat()}."
        previous = opened
    return None


def ohlc_error(candles) -> str | None:
    """Return why OHLCV values are not finite, positive or internally consistent."""
    if not isinstance(candles, list) or not candles:
        return "Candle history must be a non-empty list."
    for index, candle in enumerate(candles):
        if not isinstance(candle, dict):
            return f"Candle {index} is not an object."
        raw = [candle.get(key) for key in ("open", "high", "low", "close", "volume")]
        if any(isinstance(value, bool) for value in raw):
            return f"Candle {index} contains boolean OHLCV values."
        try:
            opened, high, low, closed = (
                float(candle[key]) for key in ("open", "high", "low", "close")
            )
            volume = float(candle["volume"])
        except (KeyError, TypeError, ValueError, OverflowError):
            return f"Candle {index} has missing or invalid OHLCV values."
        if not all(isfinite(value) and value > 0 for value in (opened, high, low, closed)):
            return f"Candle {index} has non-finite or non-positive OHLC values."
        if not isfinite(volume) or volume < 0:
            return f"Candle {index} has non-finite or negative volume."
        if high < max(opened, low, closed) or low > min(opened, high, closed):
            return f"Candle {index} has inconsistent high/low bounds."
    return None
