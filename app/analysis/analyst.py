"""Versioned, data-quality-aware analyst contract.

The analyst produces conditional research scenarios from completed historical
candles and a fresh trade in the same quote currency. Scores are evidence
weights, not probabilities; this module never creates executable orders.
"""
from __future__ import annotations

import math
import re
from datetime import datetime, timezone


TIMEFRAMES = ("15m", "1h", "4h", "6h", "1d")
_PREFERRED_VENUES = {"binance": 0, "coinbase": 1, "bybit": 2, "kraken": 3}
_REQUIRED_CANDLE_COUNT = 34


def _number(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return parsed if math.isfinite(parsed) else None


def _parse_time(value):
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        return None
    return parsed.astimezone(timezone.utc)


def _quote_from_symbol(symbol):
    normalized = str(symbol).strip().upper()
    for quote in ("USDT", "USDC", "BUSD", "FDUSD", "USD"):
        if normalized.endswith(quote) and len(normalized) > len(quote):
            return quote
    return None


def _base_from_symbol(symbol, quote):
    if not isinstance(symbol, str) or not isinstance(quote, str):
        return None
    normalized = symbol.strip().upper().replace("/", "-")
    if "-" in normalized:
        parts = normalized.split("-")
        if len(parts) != 2 or parts[1] != quote:
            return None
        base = parts[0]
    elif normalized.endswith(quote) and len(normalized) > len(quote):
        base = normalized[:-len(quote)]
    else:
        return None
    # Kraken uses XBT for Bitcoin while other venues use BTC.
    return "BTC" if base == "XBT" else base


def _validate_positive_setting(value, name):
    parsed = _number(value)
    if parsed is None or parsed <= 0:
        raise ValueError(f"{name} must be a finite positive number.")
    return parsed


def _normalize_timeframes(timeframe_rows, expected_symbol: str | None = None):
    rows = timeframe_rows if isinstance(timeframe_rows, list) else []
    by_interval = {}
    duplicates = set()
    warnings = []
    for row in rows:
        if not isinstance(row, dict):
            warnings.append("A non-object timeframe row was ignored.")
            continue
        interval = row.get("timeframe")
        if interval not in TIMEFRAMES:
            warnings.append(f"Unsupported timeframe row ignored: {interval!r}.")
            continue
        if interval in by_interval:
            duplicates.add(interval)
            continue
        by_interval[interval] = row

    # A duplicated interval is ambiguous. Exclude every row for that interval
    # instead of selecting whichever duplicate happened to arrive first.
    for interval in duplicates:
        by_interval.pop(interval, None)
    if duplicates:
        warnings.append("Duplicate timeframe rows were excluded: " + ", ".join(sorted(duplicates)) + ".")

    normalized = []
    successful = []
    missing = []
    for interval in TIMEFRAMES:
        row = by_interval.get(interval)
        analysis = row.get("analysis") if isinstance(row, dict) else None
        sample_size = None
        if isinstance(analysis, dict):
            sample_size = _number(analysis.get("sample_size"))
        if sample_size is None and isinstance(row, dict):
            sample_size = _number(row.get("analysis_candle_count"))
        interval_ms = {
            "15m": 900_000, "1h": 3_600_000, "4h": 14_400_000,
            "6h": 21_600_000, "1d": 86_400_000,
        }[interval]
        source_time = row.get("source_timestamp") if isinstance(row, dict) else None
        latest_close = row.get("latest_completed_candle_close_time") if isinstance(row, dict) else None
        completion_time = _parse_time(row.get("completion_time_timestamp")) if isinstance(row, dict) else None
        receipt_time = _parse_time(row.get("received_at")) if isinstance(row, dict) else None
        metadata_error = None
        if not isinstance(row, dict):
            metadata_error = "The timeframe row is not an object."
        elif row.get("exchange") != "binance":
            metadata_error = "The timeframe candle source is not the required Binance Spot venue."
        elif expected_symbol and row.get("symbol") != expected_symbol:
            metadata_error = "The timeframe candle symbol does not match the requested symbol."
        elif row.get("completion_time_reference") != "exchange_server_time" or completion_time is None:
            metadata_error = "Binance exchange-server-time candle finality metadata is missing."
        elif (
            row.get("completed_candles_only") is not True
            or not isinstance(analysis, dict)
            or analysis.get("completed_candles_only") is not True
        ):
            metadata_error = "The timeframe analysis is not explicitly limited to completed candles."
        elif isinstance(source_time, bool) or not isinstance(source_time, int) or source_time <= 0:
            metadata_error = "The last completed candle source timestamp is missing or invalid."
        elif (
            isinstance(row.get("analysis_candle_count"), bool)
            or not isinstance(row.get("analysis_candle_count"), int)
            or isinstance(analysis.get("sample_size"), bool)
            or not isinstance(analysis.get("sample_size"), int)
            or row.get("analysis_candle_count") != analysis.get("sample_size")
            or row.get("analysis_candle_count") < _REQUIRED_CANDLE_COUNT
        ):
            metadata_error = "The analysis sample count does not match the verified completed-candle count."
        elif isinstance(latest_close, bool) or latest_close != source_time:
            metadata_error = "The finality timestamp does not match the last completed candle close."
        elif receipt_time is None:
            metadata_error = "The candle response receipt timestamp is missing or invalid."
        elif completion_time is not None and source_time > int(completion_time.timestamp() * 1000):
            metadata_error = "The last completed candle timestamp is later than the exchange server clock."
        elif (
            completion_time is not None
            and int(completion_time.timestamp() * 1000) - source_time > interval_ms + 15_000
        ):
            metadata_error = "The latest completed candle is stale relative to the exchange server clock."
        elif (
            completion_time is not None and receipt_time is not None
            and not -5_000 <= int((completion_time - receipt_time).total_seconds() * 1000) <= 30_000
        ):
            metadata_error = "The candle response receipt is stale or clock-skewed."
        valid = (
            isinstance(analysis, dict)
            and sample_size is not None
            and sample_size >= _REQUIRED_CANDLE_COUNT
            and not metadata_error
        )
        if valid:
            clean = dict(row)
            clean["analysis"] = analysis
            clean["analysis_candle_count"] = int(sample_size)
            successful.append(clean)
        else:
            missing.append(interval)
            reason = (
                row.get("error") if isinstance(row, dict) and row.get("error")
                else metadata_error or f"At least {_REQUIRED_CANDLE_COUNT} completed candles are required."
            )
            if metadata_error:
                warnings.append(f"{interval}: {metadata_error}")
            clean = {
                "timeframe": interval,
                "exchange": row.get("exchange") if isinstance(row, dict) else "binance",
                "symbol": row.get("symbol") if isinstance(row, dict) else expected_symbol,
                "data_status": row.get("data_status", "unavailable") if isinstance(row, dict) else "unavailable",
                "source": row.get("source", "binance") if isinstance(row, dict) else "binance",
                "received_at": row.get("received_at") if isinstance(row, dict) else None,
                "source_timestamp": None,
                "completion_time_reference": None,
                "completion_time_timestamp": None,
                "completed_candles_only": False,
                "analysis": None,
                "analysis_candle_count": 0,
                "error": reason,
            }
        normalized.append(clean)
    return normalized, successful, missing, sorted(duplicates), warnings


def _normalize_observations(observations, *, generated, max_trade_age_seconds, expected_base):
    rows = observations if isinstance(observations, list) else []
    normalized = []
    eligible = []
    warnings = []
    for row in rows:
        if not isinstance(row, dict):
            warnings.append("A non-object exchange observation was ignored.")
            continue
        item = {
            "exchange": row.get("exchange"),
            "symbol": row.get("symbol"),
            "price": _number(row.get("price")),
            "quote_currency": row.get("quote_currency").upper().strip() if isinstance(row.get("quote_currency"), str) else None,
            "base_asset": None,
            "data_status": row.get("data_status", "unavailable"),
            "live_verified": row.get("live_verified") is True,
            "source_timestamp": row.get("source_timestamp"),
            "received_at": row.get("received_at"),
            "source": row.get("source"),
            "source_url": row.get("source_url"),
            "error": row.get("error"),
            "reference_eligible": False,
            "freshness_status": "unavailable",
        }
        source_time = _parse_time(item["source_timestamp"])
        received_time = _parse_time(item["received_at"])
        item["base_asset"] = _base_from_symbol(item["symbol"], item["quote_currency"])
        if (
            item["live_verified"]
            and item["data_status"] == "verified_recent_trade"
            and item["price"] is not None
            and item["price"] > 0
            and item["quote_currency"]
            and item["base_asset"] == expected_base
            and source_time is not None
            and received_time is not None
        ):
            age_at_receipt = (received_time - source_time).total_seconds()
            age_at_report = (generated - source_time).total_seconds()
            receipt_lag = (generated - received_time).total_seconds()
            if (
                -5 <= age_at_receipt <= max_trade_age_seconds
                and -5 <= age_at_report <= max_trade_age_seconds
                and -5 <= receipt_lag <= max_trade_age_seconds
            ):
                item["reference_eligible"] = True
                item["freshness_status"] = "fresh"
                item["_event_time"] = source_time
                eligible.append(item)
            else:
                item["freshness_status"] = "stale_or_clock_skewed"
        elif item["live_verified"]:
            item["freshness_status"] = "wrong_asset_or_quote_or_invalid_event_metadata"
        normalized.append(item)
    return normalized, eligible, warnings


def _confidence(direction, timeframe_rows, exchange_agreement, *, exchange_comparison_available=False):
    successful = [row for row in timeframe_rows if isinstance(row.get("analysis"), dict)]
    aligned = sum(row["analysis"].get("trend") == direction for row in successful)
    alignment = aligned / len(TIMEFRAMES)

    momentum_votes = []
    structure_votes = []
    for row in successful:
        analysis = row["analysis"]
        rsi_value = _number(analysis.get("rsi_14"))
        macd_hist = _number(analysis.get("macd_histogram"))
        if rsi_value is not None:
            momentum_votes.append(rsi_value > 50 if direction == "bullish" else rsi_value < 50)
        if macd_hist is not None:
            momentum_votes.append(macd_hist > 0 if direction == "bullish" else macd_hist < 0)

        breakout = analysis.get("breakout")
        structure = analysis.get("market_structure")
        if breakout in ("bullish", "bearish"):
            structure_votes.append(1.0 if breakout == direction else 0.0)
        elif structure in ("higher_highs_higher_lows", "lower_highs_lower_lows"):
            matching = (
                structure == "higher_highs_higher_lows" if direction == "bullish"
                else structure == "lower_highs_lower_lows"
            )
            structure_votes.append(0.8 if matching else 0.0)

    momentum = sum(momentum_votes) / len(momentum_votes) if momentum_votes else 0.0
    structure = sum(structure_votes) / len(structure_votes) if structure_votes else 0.0
    exchange = exchange_agreement
    completeness = len(successful) / len(TIMEFRAMES)
    components = {
        "timeframe_alignment_points": round(30 * alignment, 2),
        "momentum_confirmation_points": round(20 * momentum, 2),
        "structure_confirmation_points": round(15 * structure, 2),
        "verified_exchange_agreement_points": round(15 * exchange, 2),
        "data_completeness_points": round(20 * completeness, 2),
    }
    score = min(100, max(0, round(sum(components.values()))))
    label = "high" if score >= 75 else "moderate" if score >= 50 else "low"
    return {
        "score": score,
        "label": label,
        "components": components,
        "component_coverage": {
            "successful_timeframes": len(successful),
            "momentum_observations": len(momentum_votes),
            "structure_observations": len(structure_votes),
            "quote_aligned_event_time_comparison": exchange_comparison_available,
        },
    }


def _scenario(direction, current_price, atr_value, support, resistance, confidence):
    if direction == "bullish":
        trigger = resistance if resistance is not None and resistance > current_price else current_price + 0.5 * atr_value
        invalidation = support if support is not None and support < trigger else trigger - atr_value
        target_1, target_2 = trigger + 1.5 * atr_value, trigger + 3.0 * atr_value
        activation = "A completed 4h candle closes above the reference trigger."
    else:
        trigger = support if support is not None and support < current_price else current_price - 0.5 * atr_value
        invalidation = resistance if resistance is not None and resistance > trigger else trigger + atr_value
        target_1, target_2 = trigger - 1.5 * atr_value, trigger - 3.0 * atr_value
        activation = "A completed 4h candle closes below the reference trigger."
    risk = abs(trigger - invalidation)
    if risk <= 0 or not all(math.isfinite(value) and value > 0 for value in (trigger, invalidation, target_1, target_2)):
        return None
    zone_half_width = 0.15 * atr_value
    return {
        "direction": direction,
        "status": "waiting_for_completed_4h_confirmation",
        "entry_reference_range": {
            "low": round(trigger - zone_half_width, 10),
            "high": round(trigger + zone_half_width, 10),
            "trigger": round(trigger, 10),
        },
        "invalidation_level": round(invalidation, 10),
        "targets": [round(target_1, 10), round(target_2, 10)],
        "risk_reward": {
            "target_1": round(abs(target_1 - trigger) / risk, 2),
            "target_2": round(abs(target_2 - trigger) / risk, 2),
        },
        "activation_condition": activation,
        "confidence": confidence,
        "methodology": "Reference levels use the nearest available 4h support/resistance and 4h ATR, falling back to 1h only when the 4h analysis is unavailable. Targets use 1.5x and 3x ATR; invalidation uses the opposite nearby pivot or 1x ATR. This is a deterministic research framework, not a calibrated probability or execution instruction.",
    }


def build_analyst_report(
    symbol,
    timeframe_rows,
    exchange_observations,
    *,
    candle_quote_currency=None,
    generated_at=None,
    max_event_skew_seconds=5,
    max_trade_age_seconds=30,
):
    """Build a research report without mixing quote currencies or freshness semantics."""
    normalized_symbol = str(symbol).strip().upper()
    if not re.fullmatch(r"[A-Z0-9]{3,30}", normalized_symbol):
        raise ValueError("symbol must be a valid uppercase venue-pair identifier.")
    generated = _parse_time(generated_at) if generated_at else datetime.now(timezone.utc)
    if generated is None:
        raise ValueError("generated_at must be a timezone-aware ISO-8601 timestamp.")
    max_skew = _validate_positive_setting(max_event_skew_seconds, "max_event_skew_seconds")
    max_age = _validate_positive_setting(max_trade_age_seconds, "max_trade_age_seconds")
    quote = candle_quote_currency.upper() if isinstance(candle_quote_currency, str) else _quote_from_symbol(normalized_symbol)
    if quote is not None:
        quote = quote.strip()
        if not re.fullmatch(r"[A-Z0-9]{2,10}", quote):
            raise ValueError("candle_quote_currency must be a valid quote-currency code.")
    expected_base = _base_from_symbol(normalized_symbol, quote) if quote else None
    if quote and expected_base is None:
        raise ValueError("candle_quote_currency does not match the requested symbol.")

    timeframes, successful, missing, duplicates, timeframe_warnings = _normalize_timeframes(timeframe_rows, normalized_symbol)
    observations, eligible, observation_warnings = _normalize_observations(
        exchange_observations, generated=generated, max_trade_age_seconds=max_age,
        expected_base=expected_base,
    )
    quote_compatible = [row for row in eligible if quote and row["quote_currency"] == quote]
    # Prefer the newest eligible event; use venue preference only to break ties.
    preferred = sorted(
        quote_compatible,
        key=lambda row: (
            row["_event_time"],
            -_PREFERRED_VENUES.get(row.get("exchange"), 99),
        ),
        reverse=True,
    )
    current = preferred[0] if preferred else None

    spread = None
    spread_status = "insufficient_quote_compatible_venues"
    if len(quote_compatible) >= 2:
        event_times = [row["_event_time"] for row in quote_compatible]
        skew = (max(event_times) - min(event_times)).total_seconds()
        if skew <= max_skew:
            prices = [row["price"] for row in quote_compatible]
            midpoint = (max(prices) + min(prices)) / 2
            spread = (max(prices) - min(prices)) / midpoint * 100 if midpoint > 0 else None
            spread_status = "event_time_aligned" if spread is not None else "invalid_price_comparison"
        else:
            spread_status = "event_time_skew_exceeded"

    exchange_agreement = (
        1.0 if spread is not None and spread <= 0.5
        else 0.5 if spread is not None and spread <= 1.0
        else 0.0
    )
    current_price = current["price"] if current else None

    by_interval = {row["timeframe"]: row for row in successful}
    four_hour = by_interval.get("4h", {}).get("analysis", {})
    one_hour = by_interval.get("1h", {}).get("analysis", {})
    atr_value = _number(four_hour.get("atr_14")) if isinstance(four_hour, dict) else None
    if atr_value is None or atr_value <= 0:
        atr_value = _number(one_hour.get("atr_14")) if isinstance(one_hour, dict) else None
    supports = four_hour.get("support_levels") if isinstance(four_hour, dict) else None
    resistances = four_hour.get("resistance_levels") if isinstance(four_hour, dict) else None
    if not supports and isinstance(one_hour, dict):
        supports = one_hour.get("support_levels")
    if not resistances and isinstance(one_hour, dict):
        resistances = one_hour.get("resistance_levels")
    support = _number(supports[0]) if isinstance(supports, list) and supports else None
    resistance = _number(resistances[0]) if isinstance(resistances, list) and resistances else None

    coverage_status = "complete" if len(successful) == len(TIMEFRAMES) else "partial" if len(successful) >= 3 else "insufficient"
    reasons = []
    if quote is None:
        reasons.append("The candle quote currency is unknown; a compatible reference trade cannot be selected.")
    if current_price is None:
        reasons.append("No fresh verified recent trade is available in the same quote currency as the candle analysis.")
    if len(successful) < 3:
        reasons.append("Fewer than three distinct required timeframes have sufficient completed-candle analysis.")
    if atr_value is None or atr_value <= 0:
        reasons.append("A positive 4h or 1h ATR reference is unavailable.")

    scenarios = {"bullish": None, "bearish": None}
    if not reasons:
        bull_confidence = _confidence(
            "bullish", successful, exchange_agreement, exchange_comparison_available=spread is not None
        )
        bear_confidence = _confidence(
            "bearish", successful, exchange_agreement, exchange_comparison_available=spread is not None
        )
        scenarios = {
            "bullish": _scenario("bullish", current_price, atr_value, support, resistance, bull_confidence),
            "bearish": _scenario("bearish", current_price, atr_value, support, resistance, bear_confidence),
        }
        if scenarios["bullish"] is None or scenarios["bearish"] is None:
            reasons.append("Finite, positive-risk reference scenarios could not be constructed.")

    bullish_score = scenarios["bullish"]["confidence"]["score"] if scenarios["bullish"] else 0
    bearish_score = scenarios["bearish"]["confidence"]["score"] if scenarios["bearish"] else 0
    if reasons:
        bias = "insufficient_data"
    elif bullish_score >= bearish_score + 10:
        bias = "bullish_research_bias"
    elif bearish_score >= bullish_score + 10:
        bias = "bearish_research_bias"
    else:
        bias = "neutral_research_bias"

    timeframe_summary = []
    for row in timeframes:
        analysis = row.get("analysis") if isinstance(row.get("analysis"), dict) else {}
        timeframe_summary.append({
            "timeframe": row["timeframe"],
            "exchange": row.get("exchange"),
            "symbol": row.get("symbol"),
            "data_status": row.get("data_status", "unavailable"),
            "source": row.get("source", "binance"),
            "source_url": row.get("source_url"),
            "source_timestamp": row.get("source_timestamp"),
            "source_timestamp_semantics": row.get("source_timestamp_semantics"),
            "latest_completed_candle_close_time": row.get("latest_completed_candle_close_time"),
            "completed_candles_only": bool(
                row.get("completed_candles_only", analysis.get("completed_candles_only", False))
            ),
            "received_at": row.get("received_at"),
            "candle_cache_status": row.get("candle_cache_status"),
            "candle_cache_age_seconds": row.get("candle_cache_age_seconds"),
            "completed_candles": row.get("analysis_candle_count", 0),
            "trend": analysis.get("trend"),
            "rsi_14": _number(analysis.get("rsi_14")),
            "macd_histogram": _number(analysis.get("macd_histogram")),
            "breakout": analysis.get("breakout"),
            "market_structure": analysis.get("market_structure"),
            "error": row.get("error"),
        })

    exchange_comparison = []
    for row in observations:
        exchange_comparison.append({
            key: value for key, value in row.items()
            if not key.startswith("_")
        })

    return {
        "schema_version": "2.0",
        "report_type": "deterministic_ai_ready_market_research",
        "symbol": normalized_symbol,
        "generated_at": generated.isoformat(),
        "research_status": "conditional_scenarios" if not reasons else "no_opportunity",
        "research_bias": bias,
        "is_trading_signal": False,
        "execution_enabled": False,
        "candle_quote_currency": quote,
        "current_market": {
            "price": current_price,
            "quote_currency": current.get("quote_currency") if current else quote,
            "source": current.get("exchange") if current else None,
            "source_timestamp": current.get("source_timestamp") if current else None,
            "received_at": current.get("received_at") if current else None,
            "live_verified": current is not None,
        },
        "timeframe_alignment": {
            key: sum(row.get("analysis", {}).get("trend") == key for row in successful)
            for key in ("bullish", "bearish", "neutral")
        },
        "timeframes": timeframe_summary,
        "exchange_comparison": exchange_comparison,
        "scenarios": scenarios,
        "data_quality": {
            "status": coverage_status,
            "candle_coverage_status": coverage_status,
            "successful_timeframes": len(successful),
            "required_timeframes": list(TIMEFRAMES),
            "missing_timeframes": missing,
            "duplicate_timeframes": duplicates,
            "reference_trade_status": "fresh" if current else "unavailable",
            "reference_trade_quote_currency": quote,
            "reference_trade_venue": current.get("exchange") if current else None,
            "verified_recent_trade_venues": len(eligible),
            "quote_compatible_recent_trade_venues": len(quote_compatible),
            "venue_spread_pct": round(spread, 4) if spread is not None else None,
            "venue_spread_status": spread_status,
            "max_event_skew_seconds": max_skew,
            "source_identity_preserved": bool(successful) and all(
                bool(row.get("source")) and bool(row.get("exchange")) for row in successful
            ),
            "source_timestamped_timeframes": sum(
                row.get("source_timestamp") is not None for row in successful
            ),
            "source_timestamp_coverage": (
                "complete" if successful and all(row.get("source_timestamp") is not None for row in successful)
                else "partial" if any(row.get("source_timestamp") is not None for row in successful)
                else "unavailable"
            ),
            "scenario_eligible": not reasons,
            "reasons": reasons,
            "warnings": timeframe_warnings + observation_warnings,
        },
        "confidence_methodology": {
            "is_probability": False,
            "description": "Scores are bounded rule-based evidence weights, not statistically calibrated win probabilities. Missing indicators are excluded from directional votes and reported through component coverage.",
            "weights": {
                "timeframe_alignment": 30,
                "momentum_confirmation": 20,
                "market_structure_confirmation": 15,
                "verified_exchange_agreement": 15,
                "data_completeness": 20,
            },
            "labels": {"high": "75–100", "moderate": "50–74", "low": "0–49"},
        },
        "no_opportunity_reasons": reasons,
        "limitations": [
            "Research scenarios are conditional reference levels, not investment advice or execution instructions.",
            "No order placement, automated trading or exchange credentials are used.",
            "A fresh recent trade is required in the same quote currency as the candle analysis.",
            "Historical candle analysis is not live-trade verification.",
            "Cross-venue spread is reported only when event timestamps are within the configured skew window.",
            "A scenario activation requires a completed 4h candle close beyond its reference trigger.",
        ],
    }
