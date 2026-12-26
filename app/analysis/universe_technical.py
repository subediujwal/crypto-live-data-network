"""Quality-gated technical ranking for a single-venue four-timeframe candidate.

This module is deliberately pure: it accepts already retrieved candle bundles,
performs strict validation, reuses the repository's indicator calculations,
and produces directional research scores only. It never emits BUY/SELL orders
or claims a probability of profit. A fresh event-time trade and the existing
signal engine remain separate prerequisites for any directional signal.
"""
from __future__ import annotations

from datetime import datetime, timezone
import math
from typing import Any, Iterable

from app.analysis.indicators import analyze_candles, ema
from app.analysis.relative_strength import calculate_relative_strength

TIMEFRAME_MS = {"15m": 900_000, "1h": 3_600_000, "4h": 14_400_000, "1d": 86_400_000}
TIMEFRAMES = ("15m", "1h", "4h", "1d")
MIN_COMPLETED_CANDLES = 200
MAX_RECEIPT_AGE_MS = 30_000
MAX_CLOCK_SKEW_MS = 5_000


def _time(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        return None
    return parsed.astimezone(timezone.utc)


def _ms(value: Any) -> int | None:
    parsed = _time(value)
    return int(parsed.timestamp() * 1000) if parsed else None


def _number(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return parsed if math.isfinite(parsed) else None


def _clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, value))


def _validate_timeframe_row(
    row: dict,
    *,
    symbol: str,
    timeframe: str,
    generated_ms: int,
    max_receipt_age_ms: int,
) -> tuple[list[dict] | None, list[str]]:
    reasons: list[str] = []
    interval_ms = TIMEFRAME_MS[timeframe]

    if row.get("exchange") != "binance":
        reasons.append(f"{timeframe}: exchange must be Binance; mixed-venue candle bundles are not accepted.")
    if str(row.get("symbol") or "").strip().upper() != symbol:
        reasons.append(f"{timeframe}: venue symbol does not match {symbol}.")
    if row.get("timeframe") != timeframe:
        reasons.append(f"{timeframe}: timeframe metadata does not match the requested interval.")
    if row.get("completion_time_reference") != "exchange_server_time":
        reasons.append(f"{timeframe}: candle completion must be verified against exchange server time.")

    received_ms = _ms(row.get("received_at"))
    server_ms = _ms(row.get("completion_time_timestamp"))
    if received_ms is None:
        reasons.append(f"{timeframe}: missing or invalid service receipt timestamp.")
    else:
        receipt_age = generated_ms - received_ms
        if receipt_age < -MAX_CLOCK_SKEW_MS or receipt_age > max_receipt_age_ms:
            reasons.append(f"{timeframe}: service receipt is stale or future-dated ({receipt_age} ms).")
    if server_ms is None:
        reasons.append(f"{timeframe}: missing or invalid exchange server-time reference.")
    else:
        server_age = generated_ms - server_ms
        if server_age < -MAX_CLOCK_SKEW_MS or server_age > max_receipt_age_ms:
            reasons.append(f"{timeframe}: exchange server-time reference is stale or future-dated ({server_age} ms).")

    candles = row.get("candles")
    if not isinstance(candles, list) or len(candles) < MIN_COMPLETED_CANDLES:
        count = len(candles) if isinstance(candles, list) else 0
        reasons.append(
            f"{timeframe}: requires at least {MIN_COMPLETED_CANDLES} candles; received {count}."
        )
        return None, reasons

    if reasons:
        # Do not interpret candle values when source identity or provenance fails.
        return None, reasons

    previous_open_ms: int | None = None
    normalized: list[dict] = []
    for index, candle in enumerate(candles):
        if not isinstance(candle, dict):
            reasons.append(f"{timeframe}: candle {index} is not an object.")
            continue
        if candle.get("is_closed") is not True:
            reasons.append(f"{timeframe}: candle {index} is incomplete or lacks confirmed closed status.")
            continue

        open_ms = _ms(candle.get("open_time"))
        close_ms = _ms(candle.get("close_time"))
        if open_ms is None or close_ms is None:
            reasons.append(f"{timeframe}: candle {index} has an invalid or timezone-naive timestamp.")
            continue
        if open_ms % interval_ms != 0 or close_ms != open_ms + interval_ms - 1:
            reasons.append(f"{timeframe}: candle {index} has misaligned or inconsistent interval boundaries.")
            continue
        if previous_open_ms is not None and open_ms - previous_open_ms != interval_ms:
            reasons.append(f"{timeframe}: candle sequence contains a gap, overlap or out-of-order timestamp.")
            continue
        previous_open_ms = open_ms
        if server_ms is None or close_ms >= server_ms:
            reasons.append(f"{timeframe}: candle {index} is not closed at the reported exchange server time.")
            continue

        values = {
            field: _number(candle.get(field))
            for field in ("open", "high", "low", "close", "volume")
        }
        if any(value is None for value in values.values()):
            reasons.append(f"{timeframe}: candle {index} contains a missing, malformed or non-finite OHLCV value.")
            continue
        if any(values[field] <= 0 for field in ("open", "high", "low", "close")) or values["volume"] < 0:
            reasons.append(f"{timeframe}: candle {index} contains a non-positive price or negative volume.")
            continue
        if (
            values["high"] < max(values["open"], values["close"], values["low"])
            or values["low"] > min(values["open"], values["close"], values["high"])
        ):
            reasons.append(f"{timeframe}: candle {index} has inconsistent high/low bounds.")
            continue
        normalized.append({
            **candle,
            **{field: str(values[field]) for field in values},
        })

    if reasons:
        return None, reasons
    if len(normalized) != len(candles):
        return None, [f"{timeframe}: candle validation did not preserve the full supplied sequence."]

    latest_close_ms = _ms(normalized[-1].get("close_time"))
    if latest_close_ms is None:
        return None, [f"{timeframe}: latest completed candle has no valid close timestamp."]
    latest_age_ms = generated_ms - latest_close_ms
    if latest_age_ms < -MAX_CLOCK_SKEW_MS or latest_age_ms > interval_ms * 2 + MAX_CLOCK_SKEW_MS:
        return None, [
            f"{timeframe}: latest completed candle is stale or future-dated ({latest_age_ms} ms)."
        ]

    source_ms = _ms(row.get("source_timestamp"))
    if row.get("source_timestamp") is not None and source_ms != latest_close_ms:
        return None, [
            f"{timeframe}: source timestamp does not equal the last completed candle close time."
        ]
    return normalized, []


def _timeframe_metrics(candles: list[dict]) -> dict:
    analysis = analyze_candles(candles)
    closes = [float(candle["close"]) for candle in candles]
    volumes = [float(candle["volume"]) for candle in candles]
    ema_200 = ema(closes, 200)[-1]
    latest = closes[-1]
    ema_20 = analysis["ema_20"]
    ema_50 = analysis["ema_50"]
    bullish_alignment = (
        int(latest > ema_20) + int(ema_20 > ema_50) + int(ema_50 > ema_200)
    )
    bearish_alignment = (
        int(latest < ema_20) + int(ema_20 < ema_50) + int(ema_50 < ema_200)
    )
    trend_bull = bullish_alignment / 3 * 100
    trend_bear = bearish_alignment / 3 * 100

    rsi_value = analysis["rsi_14"]
    rsi_bull = _clamp((rsi_value - 30) / 40 * 100)
    macd_hist = analysis["macd_histogram"]
    macd_bull = 100.0 if macd_hist > 0 else 0.0 if macd_hist < 0 else 50.0
    momentum_values = analysis["momentum_pct"]
    return_bull = (
        _clamp(50 + (momentum_values["5_candles"] + momentum_values["20_candles"]) * 2.5)
    )
    momentum_bull = 0.4 * rsi_bull + 0.3 * macd_bull + 0.3 * return_bull
    momentum_bear = 100.0 - momentum_bull

    prior_volumes = volumes[-21:-1]
    prior_average = sum(prior_volumes) / len(prior_volumes) if prior_volumes else 0.0
    volume_ratio = volumes[-1] / prior_average if prior_average > 0 else None
    volume_score = _clamp((volume_ratio or 0.0) / 2 * 100)

    atr_pct = analysis["atr_14"] / latest * 100 if latest > 0 else None
    if atr_pct is None:
        volatility_score = 0.0
    elif 0.5 <= atr_pct <= 5.0:
        volatility_score = 100.0
    elif atr_pct < 0.5:
        volatility_score = _clamp(atr_pct / 0.5 * 100)
    else:
        volatility_score = _clamp((15.0 - atr_pct) / 10.0 * 100)

    direction = (
        "bullish" if trend_bull >= 66.67
        else "bearish" if trend_bear >= 66.67
        else "neutral"
    )
    return {
        "sample_size": len(candles),
        "latest_close": latest,
        "rsi_14": rsi_value,
        "macd": analysis["macd"],
        "macd_signal": analysis["macd_signal"],
        "macd_histogram": macd_hist,
        "ema_20": ema_20,
        "ema_50": ema_50,
        "ema_200": ema_200,
        "ema_alignment": {
            "bullish_points": bullish_alignment,
            "bearish_points": bearish_alignment,
            "direction": direction,
        },
        "volume_ratio_vs_prior_20": volume_ratio,
        "volume_score": round(volume_score, 2),
        "atr_14": analysis["atr_14"],
        "atr_pct_of_price": atr_pct,
        "volatility_score": round(volatility_score, 2),
        "support_levels": analysis["support_levels"],
        "resistance_levels": analysis["resistance_levels"],
        "breakout": analysis["breakout"],
        "market_structure": analysis["market_structure"],
        "momentum_pct": momentum_values,
        "momentum_score": {
            "bullish": round(momentum_bull, 2),
            "bearish": round(momentum_bear, 2),
        },
        "realized_volatility_pct_per_candle": analysis["realized_volatility_pct_per_candle"],
        "trend_score": {
            "bullish": round(trend_bull, 2),
            "bearish": round(trend_bear, 2),
        },
        "completed_candles_only": True,
    }


def analyze_universe_candidate(
    symbol: str,
    timeframe_rows: Iterable[dict],
    *,
    asset: dict | None = None,
    quote_volume_24h: Any,
    benchmark_timeframes: Iterable[dict] | None = None,
    generated_at: str | None = None,
    min_quote_volume: float = 1_000_000.0,
    max_receipt_age_ms: int = MAX_RECEIPT_AGE_MS,
) -> dict:
    """Validate 15m/1h/4h/1d candles and return transparent directional ranking scores.

    This is a technical shortlist only. It never emits BUY/SELL and never marks
    a candidate signal-eligible without a separate final trade verification.
    """
    normalized_symbol = str(symbol or "").strip().upper()
    if not normalized_symbol:
        raise ValueError("A venue-native symbol is required.")
    generated = _time(generated_at) if generated_at else datetime.now(timezone.utc)
    if generated is None:
        raise ValueError("generated_at must be a timezone-aware ISO-8601 timestamp.")
    if (
        isinstance(max_receipt_age_ms, bool)
        or not isinstance(max_receipt_age_ms, int)
        or max_receipt_age_ms < 1
    ):
        raise ValueError("max_receipt_age_ms must be a positive integer.")
    minimum_liquidity = _number(min_quote_volume)
    liquidity = _number(quote_volume_24h)
    if minimum_liquidity is None or minimum_liquidity <= 0:
        raise ValueError("min_quote_volume must be positive and finite.")
    if liquidity is None or liquidity <= 0:
        liquidity_reason = "A positive finite venue-specific 24-hour quote volume is required."
    else:
        liquidity_reason = None

    rows = list(timeframe_rows or [])
    benchmark_rows = list(benchmark_timeframes or [])
    by_interval: dict[str, dict] = {}
    duplicates: set[str] = set()
    for row in rows:
        if isinstance(row, dict) and row.get("timeframe") in TIMEFRAMES:
            interval = row["timeframe"]
            if interval in by_interval or interval in duplicates:
                by_interval.pop(interval, None)
                duplicates.add(interval)
            else:
                by_interval[interval] = row

    timeframe_results: dict[str, dict] = {}
    all_candles: dict[str, list[dict]] = {}
    hold_reasons: list[str] = []
    generated_ms = int(generated.timestamp() * 1000)
    validated_benchmark_rows = []
    benchmark_seen = set()
    for benchmark_row in benchmark_rows:
        if not isinstance(benchmark_row, dict):
            continue
        interval = benchmark_row.get("timeframe")
        if interval not in TIMEFRAMES or interval in benchmark_seen:
            continue
        benchmark_seen.add(interval)
        benchmark_candles, benchmark_errors = _validate_timeframe_row(
            benchmark_row,
            symbol="BTCUSDT",
            timeframe=interval,
            generated_ms=generated_ms,
            max_receipt_age_ms=max_receipt_age_ms,
        )
        if not benchmark_errors and benchmark_candles is not None:
            validated_benchmark_rows.append({**benchmark_row, "candles": benchmark_candles})
    relative_strength = calculate_relative_strength(
        rows, validated_benchmark_rows, timeframes=TIMEFRAMES
    )
    for interval in TIMEFRAMES:
        if interval in duplicates:
            hold_reasons.append(f"{interval}: duplicate timeframe observations are ambiguous.")
            timeframe_results[interval] = {"status": "invalid", "error": hold_reasons[-1]}
            continue
        row = by_interval.get(interval)
        if row is None:
            hold_reasons.append(f"{interval}: required timeframe observation is missing.")
            timeframe_results[interval] = {"status": "missing", "error": hold_reasons[-1]}
            continue
        candles, reasons = _validate_timeframe_row(
            row,
            symbol=normalized_symbol,
            timeframe=interval,
            generated_ms=generated_ms,
            max_receipt_age_ms=max_receipt_age_ms,
        )
        if reasons or candles is None:
            hold_reasons.extend(reasons or [f"{interval}: candle validation failed."])
            timeframe_results[interval] = {
                "status": "invalid",
                "source": row.get("source"),
                "source_url": row.get("source_url"),
                "received_at": row.get("received_at"),
                "completion_time_timestamp": row.get("completion_time_timestamp"),
                "error": reasons,
            }
            continue
        try:
            metrics = _timeframe_metrics(candles)
        except (KeyError, TypeError, ValueError, OverflowError) as exc:
            reason = f"{interval}: indicator calculation failed safely: {exc}"
            hold_reasons.append(reason)
            timeframe_results[interval] = {"status": "invalid", "error": [reason]}
            continue
        all_candles[interval] = candles
        timeframe_results[interval] = {
            "status": "validated",
            "exchange": "binance",
            "symbol": normalized_symbol,
            "source": row.get("source"),
            "source_url": row.get("source_url"),
            "received_at": row.get("received_at"),
            "source_timestamp": row.get("source_timestamp") or candles[-1]["close_time"],
            "completion_time_timestamp": row.get("completion_time_timestamp"),
            "candle_count": len(candles),
            "analysis": metrics,
        }

    if relative_strength.get("status") != "complete":
        hold_reasons.append("BTC relative-strength comparison is incomplete or not timestamp-aligned.")
    if liquidity_reason:
        hold_reasons.append(liquidity_reason)
    if liquidity is not None and liquidity > 0 and liquidity < minimum_liquidity:
        hold_reasons.append(
            f"24-hour venue quote volume {liquidity:g} is below the configured minimum {minimum_liquidity:g}."
        )

    if hold_reasons or len(all_candles) != len(TIMEFRAMES):
        return {
            "schema_version": "1.0",
            "report_type": "universe_candidate_technical_screen",
            "symbol": normalized_symbol,
            "asset": {
                "id": (asset or {}).get("id"),
                "name": (asset or {}).get("name"),
                "symbol": (asset or {}).get("symbol"),
            },
            "generated_at": generated.isoformat(),
            "status": "hold_data_quality",
            "signal": "HOLD",
            "directional_research_bias": "unavailable",
            "signal_eligible": False,
            "ranking_score": None,
            "data_quality_score": 0,
            "timeframes": timeframe_results,
            "hold_reasons": hold_reasons,
            "limitations": [
                "A technical shortlist is not a verified trading signal.",
                "A fresh same-venue event-time trade and the separate final signal engine are required.",
            ],
        }

    analyses = {key: value["analysis"] for key, value in timeframe_results.items()}
    bullish_agreement = sum(value["ema_alignment"]["direction"] == "bullish" for value in analyses.values())
    bearish_agreement = sum(value["ema_alignment"]["direction"] == "bearish" for value in analyses.values())
    mtf_bull = bullish_agreement / len(TIMEFRAMES) * 100
    mtf_bear = bearish_agreement / len(TIMEFRAMES) * 100
    volume_score = sum(value["volume_score"] for value in analyses.values()) / len(TIMEFRAMES)
    relative_values = [relative_strength["timeframes"][tf]["relative_performance_pct"] for tf in TIMEFRAMES]
    relative_mean = sum(relative_values) / len(relative_values)
    relative_bull = _clamp(50.0 + relative_mean * 5.0)
    relative_bear = 100.0 - relative_bull
    structure_directions = [value["market_structure"] for value in analyses.values()]
    structure_bull = sum(value == "higher_highs_higher_lows" for value in structure_directions) / len(TIMEFRAMES) * 100.0
    structure_bear = sum(value == "lower_highs_lower_lows" for value in structure_directions) / len(TIMEFRAMES) * 100.0
    volatility_score = sum(value["volatility_score"] for value in analyses.values()) / len(TIMEFRAMES)
    liquidity_score = (
        0.0 if liquidity is None or liquidity < minimum_liquidity
        else _clamp(math.log10(max(1.0, liquidity / minimum_liquidity)) / 1.0 * 100)
    )
    trend_bull = sum(value["trend_score"]["bullish"] for value in analyses.values()) / len(TIMEFRAMES)
    trend_bear = sum(value["trend_score"]["bearish"] for value in analyses.values()) / len(TIMEFRAMES)
    momentum_bull = sum(value["momentum_score"]["bullish"] for value in analyses.values()) / len(TIMEFRAMES)
    momentum_bear = sum(value["momentum_score"]["bearish"] for value in analyses.values()) / len(TIMEFRAMES)
    data_quality_score = 100.0

    weights = {
        "trend": 0.20,
        "momentum": 0.15,
        "relative_strength_vs_btc": 0.20,
        "volume": 0.15,
        "market_structure": 0.15,
        "volatility": 0.10,
        "data_quality": 0.05,
    }
    def score(direction: str) -> dict:
        values = {
            "trend": trend_bull if direction == "bullish" else trend_bear,
            "momentum": momentum_bull if direction == "bullish" else momentum_bear,
            "relative_strength_vs_btc": relative_bull if direction == "bullish" else relative_bear,
            "volume": volume_score,
            "market_structure": structure_bull if direction == "bullish" else structure_bear,
            "volatility": volatility_score,
            "data_quality": data_quality_score,
        }
        points = {key: round(value * weights[key], 2) for key, value in values.items()}
        return {"components": values, "weighted_points": points, "score": round(sum(points.values()), 2)}

    bullish = score("bullish")
    bearish = score("bearish")
    score_delta = abs(bullish["score"] - bearish["score"])
    bias = (
        "bullish" if bullish["score"] >= 55 and bullish["score"] > bearish["score"] and score_delta >= 8
        else "bearish" if bearish["score"] >= 55 and bearish["score"] > bullish["score"] and score_delta >= 8
        else "neutral"
    )
    ranking_score = max(bullish["score"], bearish["score"])
    supporting = []
    contradicting = []
    for interval in TIMEFRAMES:
        direction = analyses[interval]["ema_alignment"]["direction"]
        entry = f"{interval} EMA alignment is {direction}."
        if direction == bias and bias != "neutral":
            supporting.append(entry)
        elif direction != "neutral":
            contradicting.append(entry)
        if bias == "bullish" and analyses[interval]["macd_histogram"] <= 0:
            contradicting.append(f"{interval} MACD histogram is not positive.")
        if bias == "bearish" and analyses[interval]["macd_histogram"] >= 0:
            contradicting.append(f"{interval} MACD histogram is not negative.")
    if bias == "neutral":
        hold_reasons.append(
            "No directional bias met the minimum 55/100 score and 8-point separation rule."
        )

    return {
        "schema_version": "1.0",
        "report_type": "universe_candidate_technical_screen",
        "symbol": normalized_symbol,
        "asset": {
            "id": (asset or {}).get("id"),
            "name": (asset or {}).get("name"),
            "symbol": (asset or {}).get("symbol"),
        },
        "generated_at": generated.isoformat(),
        "status": "ranked" if bias != "neutral" else "hold_no_alignment",
        "signal": "HOLD",
        "directional_research_bias": bias,
        "signal_eligible": False,
        "ranking_score": ranking_score,
        "score_type": "transparent_weighted_research_score_not_probability",
        "scores": {"bullish": bullish, "bearish": bearish, "score_delta": round(score_delta, 2)},
        "relative_strength_vs_btc": relative_strength,
        "data_quality_score": data_quality_score,
        "timeframes": timeframe_results,
        "liquidity": {
            "quote_volume_24h": liquidity,
            "quote_currency": "venue quote asset",
            "score": round(liquidity_score, 2),
            "minimum_required": minimum_liquidity,
        },
        "supporting_evidence": supporting,
        "contradicting_evidence": contradicting,
        "hold_reasons": hold_reasons,
        "limitations": [
            "This output ranks technical research candidates; signal is deliberately HOLD.",
            "A fresh same-venue event-time trade and the separate final signal engine are required before BUY or SELL.",
            "Scores are transparent heuristic evidence weights, not calibrated probabilities or expected returns.",
            "The model uses only completed 15m, 1h, 4h and daily candles; no candles are blended across venues.",
            "Volatility scoring uses ATR as a percentage of the latest completed close; the 0.5%–5% preferred band is a research heuristic, not a guarantee of safety.",
            "The liquidity score is logarithmic from the configured minimum to ten times that minimum; the threshold and weights should be historically validated before production use.",
        ],
    }
