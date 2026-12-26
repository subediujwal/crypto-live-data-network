"""Timestamp-safe, same-venue coin-versus-Bitcoin comparison calculations."""
from __future__ import annotations

from datetime import datetime, timezone
from math import isfinite, log, sqrt
from statistics import pstdev
from typing import Any

from app.analysis.indicators import rsi


HORIZON_SECONDS = {"1h": 3600, "24h": 86400, "7d": 604800, "30d": 2592000}
INTERVAL_SECONDS = {"5m": 300, "15m": 900, "1h": 3600, "4h": 14400, "1d": 86400}
MAX_RECEIPT_AGE_SECONDS = 60
MAX_RECEIPT_SKEW_SECONDS = 60
MAX_CLOSE_TIME_SKEW_MS = 1000


def _timestamp(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            return None
        return parsed.astimezone(timezone.utc)
    except (TypeError, ValueError):
        return None


def _closed_rows(market: dict, interval_seconds: int) -> dict[str, dict]:
    rows = market.get("candles")
    if not isinstance(rows, list):
        return {}
    output = {}
    seen_timestamps = set()
    for candle in rows:
        if not isinstance(candle, dict) or candle.get("is_closed") is not True:
            continue
        opened = _timestamp(candle.get("open_time"))
        if opened is None:
            continue
        key = opened.isoformat()
        if key in seen_timestamps:
            raise ValueError("Duplicate candle timestamp; comparison is withheld.")
        seen_timestamps.add(key)
        closed = _timestamp(candle.get("close_time"))
        try:
            close = float(candle.get("close"))
            volume = float(candle.get("quote_volume", candle.get("volume")))
        except (TypeError, ValueError, OverflowError):
            continue
        if (
            closed is None or closed <= opened
            or abs((closed - opened).total_seconds() - interval_seconds) > 2
            or not (isfinite(close) and isfinite(volume) and close > 0 and volume >= 0)
        ):
            continue
        output[key] = {
            "time": key, "close": close, "volume": volume,
            "open_time": opened, "close_time": closed,
        }
    return output


CONTIGUITY_TOLERANCE_SECONDS = 1.0


def _observed_max_gap_seconds(rows: list[dict]) -> float:
    """Maximum positive adjacent gap across the full sorted synchronized series."""
    stamps = [_timestamp(row.get("time")) for row in rows]
    gaps = [
        (right - left).total_seconds()
        for left, right in zip(stamps, stamps[1:])
        if left is not None and right is not None and right > left
    ]
    return max(gaps, default=0.0)


def _latest_run_max_gap_seconds(rows: list[dict]) -> float:
    stamps = [_timestamp(row.get("time")) for row in rows]
    gaps = [
        (right - left).total_seconds()
        for left, right in zip(stamps, stamps[1:])
        if left is not None and right is not None and right > left
    ]
    return max(gaps, default=0.0)


def _latest_contiguous_run(rows: list[dict], interval_seconds: int) -> list[dict]:
    """Keep only the latest run; non-positive or out-of-tolerance gaps break continuity."""
    latest_run: list[dict] = []
    for row in rows:
        stamp = _timestamp(row.get("time"))
        if stamp is None:
            latest_run = []
            continue
        if not latest_run:
            latest_run = [row]
            continue
        previous = _timestamp(latest_run[-1].get("time"))
        delta = (stamp - previous).total_seconds() if previous else None
        if (
            delta is not None
            and delta > 0
            and abs(delta - interval_seconds) <= CONTIGUITY_TOLERANCE_SECONDS
        ):
            latest_run.append(row)
        else:
            latest_run = [row]
    return latest_run


def _pearson(left: list[float], right: list[float]) -> float | None:
    if len(left) != len(right) or len(left) < 20:
        return None
    lm, rm = sum(left) / len(left), sum(right) / len(right)
    lc = [x - lm for x in left]
    rc = [x - rm for x in right]
    denom = sqrt(sum(x*x for x in lc) * sum(x*x for x in rc))
    return sum(x*y for x, y in zip(lc, rc)) / denom if denom else None


def bounded_score(value: float) -> float:
    """Clamp a finite numeric evidence score to the documented 0–100 range."""
    parsed = float(value)
    if not isfinite(parsed):
        raise ValueError("Score must be finite.")
    return round(max(0.0, min(100.0, parsed)), 1)


def _return(series: list[dict], bars: int) -> float | None:
    if bars < 1 or len(series) <= bars:
        return None
    start, end = series[-bars-1]["close"], series[-1]["close"]
    return end / start - 1 if start > 0 else None


def _receipt_age(now: datetime, market: dict) -> float | None:
    received = _timestamp(market.get("received_at"))
    return (now - received).total_seconds() if received else None


def build_coin_comparison(coin_market: dict, btc_market: dict, *, interval: str,
                          score_horizon: str | None = None,
                          now: datetime | None = None) -> dict:
    """Build comparison from contiguous, synchronized, recently received candles."""
    if interval not in INTERVAL_SECONDS:
        raise ValueError("Unsupported candle interval.")
    if score_horizon is not None and score_horizon not in HORIZON_SECONDS:
        raise ValueError("Unsupported relative-strength score horizon.")
    if coin_market.get("exchange") != btc_market.get("exchange"):
        raise ValueError("Coin and BTC observations must come from the same exchange.")
    if coin_market.get("timeframe") != interval or btc_market.get("timeframe") != interval:
        raise ValueError("Coin and BTC candle intervals do not match.")
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None:
        raise ValueError("Comparison reference time must be timezone-aware.")
    current = current.astimezone(timezone.utc)
    interval_seconds = INTERVAL_SECONDS[interval]
    coin_rows = _closed_rows(coin_market, interval_seconds)
    btc_rows = _closed_rows(btc_market, interval_seconds)
    common = sorted(set(coin_rows).intersection(btc_rows))
    if len(common) < 2:
        return {
            "status": "insufficient_data", "interval": interval,
            "observations": [], "matched_observation_count": 0,
            "synchronized_observation_count": len(common),
            "data_quality": {
                "synchronized_samples": len(common),
                "total_synchronized_samples": len(common),
                "continuous_segments": 0,
                "latest_run_samples": len(common),
                "discarded_samples": 0,
                "observed_max_gap_seconds": 0.0,
                "latest_run_max_gap_seconds": 0.0,
                "expected_interval_seconds": interval_seconds,
                "gap_detected": False,
                "contiguity_tolerance_seconds": CONTIGUITY_TOLERANCE_SECONDS,
            },
            "limitations": ["Fewer than two synchronized completed candles are available."],
        }

    synchronized_rows = [
        {
            "time": key,
            "coin_price": coin_rows[key]["close"],
            "btc_price": btc_rows[key]["close"],
            "coin_volume": coin_rows[key]["volume"],
            "btc_volume": btc_rows[key]["volume"],
            "ratio": coin_rows[key]["close"] / btc_rows[key]["close"],
        }
        for key in common
    ]
    observed_max_gap = _observed_max_gap_seconds(synchronized_rows)
    rows = _latest_contiguous_run(synchronized_rows, interval_seconds)
    discarded = len(synchronized_rows) - len(rows)
    latest_run_max_gap = _latest_run_max_gap_seconds(rows)
    coin_latest_close = coin_rows[common[-1]]["close_time"]
    btc_latest_close = btc_rows[common[-1]]["close_time"]
    coin_age = (current - coin_latest_close).total_seconds()
    btc_age = (current - btc_latest_close).total_seconds()
    max_age = 36 * 3600 if interval == "1d" else interval_seconds * 3
    coin_receipt_age = _receipt_age(current, coin_market)
    btc_receipt_age = _receipt_age(current, btc_market)
    receipt_skew = abs(coin_receipt_age - btc_receipt_age) if (
        coin_receipt_age is not None and btc_receipt_age is not None
    ) else None
    close_skew_ms = abs((coin_latest_close - btc_latest_close).total_seconds() * 1000)
    close_fresh = (
        -5 <= coin_age <= max_age
        and -5 <= btc_age <= max_age
        and close_skew_ms <= MAX_CLOSE_TIME_SKEW_MS
    )
    receipt_fresh = (
        coin_receipt_age is not None and btc_receipt_age is not None
        and -5 <= coin_receipt_age <= MAX_RECEIPT_AGE_SECONDS
        and -5 <= btc_receipt_age <= MAX_RECEIPT_AGE_SECONDS
        and receipt_skew is not None and receipt_skew <= MAX_RECEIPT_SKEW_SECONDS
    )
    fresh = close_fresh and receipt_fresh
    limitations = []
    if discarded:
        limitations.append(
            f"{discarded} non-contiguous synchronized candle observations were excluded; only the latest continuous run is analyzed."
        )
    if not close_fresh:
        limitations.append("Coin and BTC latest candle close times are stale or do not match within one second; decision output is withheld.")
    if not receipt_fresh:
        limitations.append("Coin and BTC source receipt timestamps are missing, stale, future-dated or too far apart; decision output is withheld.")
    if len(rows) < 2:
        limitations.append("Fewer than two consecutive synchronized candles remain after gap filtering.")

    coin_returns, btc_returns = [], []
    for previous, current_row in zip(rows, rows[1:]):
        coin_returns.append(log(current_row["coin_price"] / previous["coin_price"]))
        btc_returns.append(log(current_row["btc_price"] / previous["btc_price"]))
    correlation = _pearson(coin_returns, btc_returns)
    correlation_by_horizon = {}
    horizons = {}
    for label, seconds in HORIZON_SECONDS.items():
        if seconds < interval_seconds:
            bars = None
            horizon_status = "unavailable_for_interval"
            cr = br = relative = None
            window_coin = window_btc = []
            horizon_corr = None
            corr_status = "unavailable_for_interval"
        else:
            bars = seconds // interval_seconds
            cr = _return([{"close": row["coin_price"]} for row in rows], bars)
            br = _return([{"close": row["btc_price"]} for row in rows], bars)
            window_coin = coin_returns[-bars:]
            window_btc = btc_returns[-bars:]
            complete = len(window_coin) == bars and len(window_btc) == bars
            if not complete:
                horizon_status = "insufficient_history"
                corr_status = "insufficient_history"
                relative = horizon_corr = None
            else:
                relative = ((1 + cr) / (1 + br) - 1) if cr is not None and br is not None and br > -1 else None
                horizon_status = "available" if relative is not None else "insufficient_sample"
                if bars < 20:
                    # Pearson's minimum paired-sample rule is independent of
                    # the availability of a simple point-to-point return.
                    horizon_corr = None
                    corr_status = "insufficient_sample"
                else:
                    horizon_corr = _pearson(window_coin, window_btc)
                    corr_status = "available" if horizon_corr is not None else "insufficient_sample"
        horizons[label] = {
            "coin_return": cr, "bitcoin_return": br, "relative_return": relative,
            "value": relative, "sample_pairs": len(window_coin),
            "observations_required": bars + 1 if bars is not None else None,
            "status": horizon_status,
        }
        correlation_by_horizon[label] = {
            "value": horizon_corr, "sample_pairs": len(window_coin),
            "sample_size": len(window_coin), "status": corr_status,
        }
    if not fresh:
        for item in horizons.values():
            item.update({"coin_return": None, "bitcoin_return": None, "relative_return": None, "status": "stale"})
        for item in correlation_by_horizon.values():
            item.update({"value": None, "status": "stale"})
        correlation = None

    trend_window = rows[-min(20, len(rows)):] if rows else []
    if trend_window:
        coin_trend = "bullish" if rows[-1]["coin_price"] > sum(r["coin_price"] for r in trend_window) / len(trend_window) else "bearish"
        btc_trend = "bullish" if rows[-1]["btc_price"] > sum(r["btc_price"] for r in trend_window) / len(trend_window) else "bearish"
    else:
        coin_trend = btc_trend = "insufficient_data"
    selected_horizon = score_horizon or ("24h" if interval == "1d" else "1h" if interval in ("5m", "15m", "1h") else "7d")
    selected_relative = horizons[selected_horizon]["relative_return"]
    coin_vol = pstdev(coin_returns) if fresh and len(coin_returns) > 1 else None
    btc_vol = pstdev(btc_returns) if fresh and len(btc_returns) > 1 else None
    coin_rsi = btc_rsi = None
    if fresh and len(rows) >= 15:
        coin_rsi = rsi([row["coin_price"] for row in rows], 14)[-1]
        btc_rsi = rsi([row["btc_price"] for row in rows], 14)[-1]
    score = None
    evidence = []
    if fresh and len(rows) >= 20 and correlation is not None and selected_relative is not None:
        relative_component = max(0, min(100, 50 + selected_relative * 500))
        momentum_component = max(0, min(100, 50 + (coin_rsi - btc_rsi))) if coin_rsi is not None and btc_rsi is not None else 50
        trend_component = (100 if coin_trend == "bullish" else 0) if coin_trend != btc_trend else 50
        consistency = sum(1 if a > b else 0.5 if a == b else 0 for a,b in zip(coin_returns,btc_returns)) / len(coin_returns) * 100
        volume_window = rows[-min(20, len(rows)):]
        coin_relative_volume = rows[-1]["coin_volume"] / max(sum(x["coin_volume"] for x in volume_window) / len(volume_window), 1e-12)
        btc_relative_volume = rows[-1]["btc_volume"] / max(sum(x["btc_volume"] for x in volume_window) / len(volume_window), 1e-12)
        volume_component = max(0, min(100, 50 + (coin_relative_volume - btc_relative_volume) * 20))
        correlation_component = 50
        volatility_component = 50 if coin_vol is None or btc_vol is None else max(0, min(50, 50 - abs(coin_vol-btc_vol)*1000))
        score = bounded_score(.25*relative_component + .15*trend_component +
                              .15*consistency + .10*volume_component +
                              .15*momentum_component + .10*correlation_component +
                              .10*volatility_component)
        evidence = [
            f"Relative performance component: {relative_component:.1f}/100.",
            f"RSI momentum: coin {coin_rsi:.1f} vs BTC {btc_rsi:.1f}; momentum component {momentum_component:.1f}/100." if coin_rsi is not None and btc_rsi is not None else "RSI momentum unavailable; neutral momentum component used.",
            f"Trend direction: coin {coin_trend}; BTC {btc_trend}.",
            f"Coin beat BTC in {consistency:.1f}% of synchronized candle intervals.",
            f"Return correlation: {correlation:.3f}.",
            "Relative volume compares each asset quote-volume candle with its own 20-candle average; coin relative-volume factor %.2f vs BTC %.2f." % (coin_relative_volume, btc_relative_volume),
        ]
    else:
        limitations.append("Relative-strength score requires fresh data, at least 20 synchronized returns and a supported return horizon.")
    classification = "INSUFFICIENT DATA" if score is None else (
        "STRONGER THAN BTC" if score >= 55 else "WEAKER THAN BTC" if score <= 45 else "NEUTRAL")
    if score is None:
        trend = "INSUFFICIENT DATA"
    elif coin_trend == "bullish" and selected_relative >= 0.05:
        trend = "STRONG BULLISH"
    elif coin_trend == "bullish" and selected_relative > 0:
        trend = "BULLISH"
    elif coin_trend == "bearish" and selected_relative <= -0.05:
        trend = "STRONG BEARISH"
    elif coin_trend == "bearish" and selected_relative < 0:
        trend = "BEARISH"
    else:
        trend = "NEUTRAL"
    if not fresh:
        correlation_interpretation = "Stale data; correlation is withheld."
    elif correlation is None:
        correlation_interpretation = "Insufficient synchronized return sample."
    elif correlation >= 0.7:
        correlation_interpretation = "High positive correlation; coin tends to move with BTC."
    elif correlation <= -0.3:
        correlation_interpretation = "Negative correlation; coin has often moved opposite BTC."
    elif correlation < 0.3:
        correlation_interpretation = "Low correlation; coin has shown more independent movement."
    else:
        correlation_interpretation = "Moderate positive correlation with BTC."
    if not fresh or correlation is None or selected_relative is None:
        market_behaviour = "Insufficient synchronized data to classify market behaviour"
    elif correlation <= -0.3:
        market_behaviour = "Moving inversely to BTC"
    elif abs(correlation) < 0.3:
        market_behaviour = "Moving independently from BTC"
    elif coin_trend == "bullish" and btc_trend == "bullish" and selected_relative > 0:
        market_behaviour = "Outperforming BTC in an uptrend"
    elif coin_trend == "bullish" and btc_trend == "bullish" and selected_relative < 0:
        market_behaviour = "Underperforming BTC in an uptrend"
    elif coin_trend == "bullish" and btc_trend == "bearish":
        market_behaviour = "Holding strength during BTC weakness"
    elif coin_trend == "bearish" and btc_trend == "bullish":
        market_behaviour = "Losing strength during BTC strength"
    else:
        market_behaviour = "Moving broadly with BTC"
    return {
        "status": "available" if fresh and len(rows) >= 2 else "stale" if not fresh else "insufficient_data",
        "interval": interval, "score_horizon": selected_horizon, "exchange": coin_market.get("exchange"),
        "source": coin_market.get("source"), "source_url": coin_market.get("source_url"),
        "sources": {
            "coin": {"source": coin_market.get("source"), "source_url": coin_market.get("source_url")},
            "bitcoin": {"source": btc_market.get("source"), "source_url": btc_market.get("source_url")},
        },
        "source_timestamps": {"coin": coin_latest_close.isoformat(), "bitcoin": btc_latest_close.isoformat()},
        "received_at": {"coin": coin_market.get("received_at"), "bitcoin": btc_market.get("received_at")},
        "freshness": {
            "age_seconds": coin_age, "bitcoin_age_seconds": btc_age, "max_age_seconds": max_age,
            "coin_receipt_age_seconds": coin_receipt_age, "bitcoin_receipt_age_seconds": btc_receipt_age,
            "receipt_skew_seconds": receipt_skew, "close_time_skew_ms": close_skew_ms, "fresh": fresh,
        },
        "observations": rows, "matched_observation_count": len(rows),
        "synchronized_observation_count": len(synchronized_rows),
        "discarded_noncontiguous_observation_count": discarded,
        "data_quality": {
            "synchronized_samples": len(synchronized_rows),
            "total_synchronized_samples": len(synchronized_rows),
            "continuous_segments": 1 + sum(1 for a, b in zip(synchronized_rows, synchronized_rows[1:]) if (_timestamp(b["time"]) - _timestamp(a["time"])).total_seconds() > interval_seconds + CONTIGUITY_TOLERANCE_SECONDS or (_timestamp(b["time"]) - _timestamp(a["time"])).total_seconds() <= 0),
            "latest_run_samples": len(rows),
            "discarded_samples": discarded,
            "observed_max_gap_seconds": observed_max_gap,
            "latest_run_max_gap_seconds": latest_run_max_gap,
            "expected_interval_seconds": interval_seconds,
            "gap_detected": len(rows) < len(synchronized_rows),
            "contiguity_tolerance_seconds": CONTIGUITY_TOLERANCE_SECONDS,
        },
        "relative_returns": horizons, "correlation": {"value": correlation,
            "sample_size": len(coin_returns), "status": "stale" if not fresh else "available" if correlation is not None else "insufficient_sample"},
        "correlation_by_horizon": correlation_by_horizon,
        "relative_strength": {"score": score, "label": "Evidence weight, not probability of profit.",
            "classification": classification, "evidence": evidence},
        "market_trend": trend, "market_behaviour": market_behaviour, "coin_trend": coin_trend, "bitcoin_trend": btc_trend,
        "correlation_interpretation": correlation_interpretation,
        "rsi": {"coin": coin_rsi, "bitcoin": btc_rsi, "period": 14},
        "volatility": {"coin_pct_per_candle": coin_vol * 100 if coin_vol is not None else None,
                       "bitcoin_pct_per_candle": btc_vol * 100 if btc_vol is not None else None},
        "limitations": limitations + [
            "Only completed Binance Spot candles with identical open timestamps and continuous intervals are compared.",
            "Both source receipt times and latest coin/BTC candle close times must be fresh and synchronized.",
            "USD/USDT aggregated quote metrics are not substituted for synchronized exchange candles.",
            "No automated trading or order execution is available.",
        ],
        "methodology": "Relative return = (1 + coin return) / (1 + BTC return) - 1. Pearson correlation uses synchronized log returns. The score is a deterministic weighted evidence index, not a profit probability.",
    }
