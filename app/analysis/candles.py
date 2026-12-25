"""Strict fixed-interval candle-window validation shared by analysis routes."""
from __future__ import annotations

from datetime import datetime, timedelta

# Binance fixed intervals supported by the analysis API. Monthly candles are
# calendar-variable and deliberately excluded until calendar-boundary support
# is implemented and tested.
INTERVAL_CONFIG = {
    "1s": (1_000, 0),
    "1m": (60_000, 0),
    "3m": (180_000, 0),
    "5m": (300_000, 0),
    "15m": (900_000, 0),
    "30m": (1_800_000, 0),
    "1h": (3_600_000, 0),
    "2h": (7_200_000, 0),
    "4h": (14_400_000, 0),
    "6h": (21_600_000, 0),
    "8h": (28_800_000, 0),
    "12h": (43_200_000, 0),
    "1d": (86_400_000, 0),
    "3d": (259_200_000, 0),
    # Binance weekly candles open on Monday 00:00 UTC (Unix epoch + 4 days).
    "1w": (604_800_000, 345_600_000),
}


def interval_config(interval: str) -> tuple[int, int]:
    """Return interval milliseconds and UTC alignment offset."""
    try:
        return INTERVAL_CONFIG[interval]
    except (KeyError, TypeError) as exc:
        raise ValueError(
            "This analysis route requires a supported fixed-length interval; "
            "calendar-month candles are not supported."
        ) from exc


def continuity_error(
    candles,
    interval_ms: int,
    *,
    alignment_offset_ms: int = 0,
    require_close_time: bool = True,
    close_time_inclusive: bool = True,
) -> str | None:
    """Return why a candle series is not contiguous or interval-consistent."""
    if isinstance(interval_ms, bool) or not isinstance(interval_ms, int) or interval_ms <= 0:
        return "The candle interval must be a positive integer number of milliseconds."
    if (isinstance(alignment_offset_ms, bool) or not isinstance(alignment_offset_ms, int)
            or not 0 <= alignment_offset_ms < interval_ms):
        return "The candle alignment offset is invalid."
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
        if opened_ms % interval_ms != alignment_offset_ms:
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
