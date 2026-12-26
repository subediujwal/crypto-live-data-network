"""Timestamp-aligned coin-versus-BTC relative-strength calculations.

Only completed candles with identical close timestamps are compared. The
result is a descriptive return differential, not a forecast or signal.
"""
from __future__ import annotations

import math
from typing import Any


def _positive(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return parsed if math.isfinite(parsed) and parsed > 0 else None


def calculate_relative_strength(
    coin_timeframes: list[dict],
    btc_timeframes: list[dict],
    *,
    timeframes: tuple[str, ...] = ("15m", "1h", "4h", "1d"),
    lookback: int = 20,
) -> dict:
    """Compare same-interval candle returns only when close timestamps align."""
    if isinstance(lookback, bool) or not isinstance(lookback, int) or lookback < 2:
        raise ValueError("lookback must be an integer of at least 2")

    def index_rows(rows: list[dict]) -> dict[str, dict]:
        indexed = {}
        for row in rows if isinstance(rows, list) else []:
            if isinstance(row, dict) and isinstance(row.get("timeframe"), str):
                if row["timeframe"] in indexed:
                    indexed[row["timeframe"]] = {}
                else:
                    indexed[row["timeframe"]] = row
        return indexed

    coin_by_tf = index_rows(coin_timeframes)
    btc_by_tf = index_rows(btc_timeframes)
    results = {}
    for timeframe in timeframes:
        coin_row = coin_by_tf.get(timeframe)
        btc_row = btc_by_tf.get(timeframe)
        if not isinstance(coin_row, dict) or not isinstance(btc_row, dict):
            results[timeframe] = {"status": "unavailable", "reason": "Coin or BTC timeframe data is missing or duplicated."}
            continue
        coin_candles = coin_row.get("candles")
        btc_candles = btc_row.get("candles")
        if not isinstance(coin_candles, list) or not isinstance(btc_candles, list):
            results[timeframe] = {"status": "unavailable", "reason": "Candle arrays are missing."}
            continue
        coin_by_close = {
            candle.get("close_time"): candle for candle in coin_candles
            if isinstance(candle, dict) and candle.get("is_closed") is True
            and isinstance(candle.get("close_time"), str)
        }
        btc_by_close = {
            candle.get("close_time"): candle for candle in btc_candles
            if isinstance(candle, dict) and candle.get("is_closed") is True
            and isinstance(candle.get("close_time"), str)
        }
        common = sorted(set(coin_by_close).intersection(btc_by_close))
        if len(common) < 2:
            results[timeframe] = {"status": "unavailable", "reason": "Fewer than two exactly timestamp-aligned completed candle pairs."}
            continue
        aligned = []
        invalid = False
        for close_time in common[-lookback:]:
            coin_close = _positive(coin_by_close[close_time].get("close"))
            btc_close = _positive(btc_by_close[close_time].get("close"))
            if coin_close is None or btc_close is None:
                invalid = True
                break
            aligned.append((close_time, coin_close, btc_close))
        if invalid or len(aligned) < 2:
            results[timeframe] = {"status": "invalid_data", "reason": "Aligned candles contain invalid or non-positive closes."}
            continue
        first, last = aligned[0], aligned[-1]
        coin_return = (last[1] / first[1] - 1.0) * 100.0
        btc_return = (last[2] / first[2] - 1.0) * 100.0
        latest_coin_bar_return = (last[1] / aligned[-2][1] - 1.0) * 100.0
        latest_btc_bar_return = (last[2] / aligned[-2][2] - 1.0) * 100.0
        differential = coin_return - btc_return
        latest_differential = latest_coin_bar_return - latest_btc_bar_return
        results[timeframe] = {
            "status": "aligned",
            "aligned_candle_count": len(aligned),
            "first_close_time": first[0],
            "last_close_time": last[0],
            "coin_return_pct": round(coin_return, 6),
            "btc_return_pct": round(btc_return, 6),
            "relative_performance_pct": round(differential, 6),
            "latest_bar_relative_performance_pct": round(latest_differential, 6),
            "direction": "outperforming" if differential > 0 else "underperforming" if differential < 0 else "matching",
            "relative_strength_trend": "strengthening" if differential > 0 and latest_differential > 0 else "weakening" if differential < 0 and latest_differential < 0 else "mixed",
            "timestamp_alignment": "exact_close_time_intersection",
        }
    available = [v for v in results.values() if v.get("status") == "aligned"]
    return {
        "status": "complete" if len(available) == len(timeframes) else "partial" if available else "unavailable",
        "benchmark": "BTCUSDT",
        "method": "aligned_completed_candle_return_differential",
        "lookback_candles": lookback,
        "timeframes": results,
    }
