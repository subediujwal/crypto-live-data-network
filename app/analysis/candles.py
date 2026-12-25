"""Candle series continuity checks for fixed-length intervals."""
from __future__ import annotations

from datetime import datetime, timedelta


def continuity_error(candles, interval_ms: int) -> str | None:
    """Return why ``candles`` is not a gap-free series, or None if it is.

    Open times must be ISO-8601 with a timezone and exactly one interval apart.
    A forming candle is included, so a gap just before it is also found.
    """
    step = timedelta(milliseconds=interval_ms)
    previous = None
    for candle in candles:
        try:
            opened = datetime.fromisoformat(candle["open_time"])
        except (KeyError, TypeError, ValueError):
            return "A candle has a missing or invalid open time."
        if opened.utcoffset() is None:
            return "A candle open time has no timezone."
        if previous is not None and opened - previous != step:
            if opened - previous > step:
                return f"Candle history is missing intervals after {previous.isoformat()}."
            return f"Candle history is duplicated or out of order at {opened.isoformat()}."
        previous = opened
    return None
