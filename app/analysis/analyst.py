"""Deterministic, data-quality-aware analyst snapshots for AI consumers.

This module does not predict prices or generate executable trading instructions.
It converts verified exchange observations and completed-candle indicators into
conditional research scenarios with explicit provenance and limitations.
"""
from __future__ import annotations

import math
from datetime import datetime, timezone


TIMEFRAMES = ("15m", "1h", "4h", "6h", "1d")


def _number(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return parsed if math.isfinite(parsed) else None


def _confidence(direction, timeframe_rows, verified_prices, venue_spread_pct):
    successful = [row for row in timeframe_rows if isinstance(row.get("analysis"), dict)]
    aligned = sum(row["analysis"].get("trend") == direction for row in successful)
    alignment = aligned / len(TIMEFRAMES) if TIMEFRAMES else 0.0
    momentum_votes = []
    structure_votes = []
    for row in successful:
        analysis = row["analysis"]
        rsi_value = _number(analysis.get("rsi_14"))
        macd_hist = _number(analysis.get("macd_histogram"))
        momentum_votes.extend([
            rsi_value is not None and (rsi_value > 50 if direction == "bullish" else rsi_value < 50),
            macd_hist is not None and (macd_hist > 0 if direction == "bullish" else macd_hist < 0),
        ])
        breakout = analysis.get("breakout")
        structure = analysis.get("market_structure")
        if direction == "bullish":
            structure_votes.append(1.0 if breakout == "bullish" else 0.8 if structure == "higher_highs_higher_lows" else 0.25)
        else:
            structure_votes.append(1.0 if breakout == "bearish" else 0.8 if structure == "lower_highs_lower_lows" else 0.25)
    momentum = sum(momentum_votes) / len(momentum_votes) if momentum_votes else 0.0
    structure = sum(structure_votes) / len(structure_votes) if structure_votes else 0.0
    if len(verified_prices) >= 2:
        exchange = 1.0 if venue_spread_pct is not None and venue_spread_pct <= 0.5 else 0.5 if venue_spread_pct is not None else 0.25
    elif len(verified_prices) == 1:
        exchange = 0.4
    else:
        exchange = 0.0
    completeness = len(successful) / len(TIMEFRAMES)
    components = {
        "timeframe_alignment_points": round(30 * alignment, 2),
        "momentum_confirmation_points": round(20 * momentum, 2),
        "structure_confirmation_points": round(15 * structure, 2),
        "verified_exchange_agreement_points": round(15 * exchange, 2),
        "data_completeness_points": round(20 * completeness, 2),
    }
    score = round(sum(components.values()))
    label = "high" if score >= 75 else "moderate" if score >= 50 else "low"
    return {"score": score, "label": label, "components": components}


def _scenario(direction, current_price, atr_value, support, resistance, confidence):
    if direction == "bullish":
        trigger = resistance if resistance is not None and resistance > current_price else current_price + 0.5 * atr_value
        invalidation = support if support is not None and support < trigger else trigger - atr_value
        target_1 = trigger + 1.5 * atr_value
        target_2 = trigger + 3.0 * atr_value
        activated = current_price >= trigger
        activation = "A completed 4h candle closes above the reference trigger."
    else:
        trigger = support if support is not None and support < current_price else current_price - 0.5 * atr_value
        invalidation = resistance if resistance is not None and resistance > trigger else trigger + atr_value
        target_1 = trigger - 1.5 * atr_value
        target_2 = trigger - 3.0 * atr_value
        activated = current_price <= trigger
        activation = "A completed 4h candle closes below the reference trigger."
    risk = abs(trigger - invalidation)
    reward_1 = abs(target_1 - trigger)
    reward_2 = abs(target_2 - trigger)
    if risk <= 0 or not all(math.isfinite(x) for x in (trigger, invalidation, target_1, target_2)):
        return None
    zone_half_width = 0.15 * atr_value
    return {
        "direction": direction,
        "status": "trigger_condition_met_reference_only" if activated else "waiting_for_confirmation",
        "entry_reference_range": {
            "low": round(trigger - zone_half_width, 10),
            "high": round(trigger + zone_half_width, 10),
            "trigger": round(trigger, 10),
        },
        "invalidation_level": round(invalidation, 10),
        "targets": [round(target_1, 10), round(target_2, 10)],
        "risk_reward": {
            "target_1": round(reward_1 / risk, 2),
            "target_2": round(reward_2 / risk, 2),
        },
        "activation_condition": activation,
        "confidence": confidence,
        "methodology": "Reference levels are derived from the nearest 4h support/resistance and 4h ATR. Targets use 1.5x and 3x ATR from the trigger; invalidation uses the opposite nearby pivot or 1x ATR. This is a deterministic research framework, not a calibrated probability or execution instruction.",
    }


def build_analyst_report(symbol, timeframe_rows, exchange_observations, *, generated_at=None):
    """Build a structured report from independently fetched venue and candle data."""
    normalized_symbol = str(symbol).strip().upper()
    timeframe_rows = list(timeframe_rows or [])
    exchange_observations = list(exchange_observations or [])
    successful = [row for row in timeframe_rows if isinstance(row.get("analysis"), dict)]
    trends = [row["analysis"].get("trend") for row in successful]
    trend_counts = {key: trends.count(key) for key in ("bullish", "bearish", "neutral")}
    verified = [
        row for row in exchange_observations
        if row.get("live_verified") is True and row.get("data_status") == "verified_recent_trade"
        and _number(row.get("price")) is not None and _number(row.get("price")) > 0
    ]
    preferred = sorted(verified, key=lambda row: (row.get("exchange") != "binance", row.get("exchange") != "coinbase"))
    current = preferred[0] if preferred else None
    current_price = _number(current.get("price")) if current else None
    quote_groups = {}
    for row in verified:
        quote = row.get("quote_currency")
        if isinstance(quote, str) and quote:
            quote_groups.setdefault(quote, []).append(_number(row.get("price")))
    comparable_prices = max(quote_groups.values(), key=len) if quote_groups else []
    comparable_prices = [price for price in comparable_prices if price is not None]
    spread = None
    if len(comparable_prices) >= 2:
        midpoint = (max(comparable_prices) + min(comparable_prices)) / 2
        spread = (max(comparable_prices) - min(comparable_prices)) / midpoint * 100 if midpoint > 0 else None

    by_interval = {row.get("timeframe"): row for row in successful}
    four_hour = by_interval.get("4h", {}).get("analysis", {})
    one_hour = by_interval.get("1h", {}).get("analysis", {})
    atr_value = _number(four_hour.get("atr_14")) or _number(one_hour.get("atr_14"))
    supports = four_hour.get("support_levels") or one_hour.get("support_levels") or []
    resistances = four_hour.get("resistance_levels") or one_hour.get("resistance_levels") or []
    support = _number(supports[0]) if supports else None
    resistance = _number(resistances[0]) if resistances else None

    if len(successful) == len(TIMEFRAMES) and len(verified) >= 1:
        quality_status = "verified"
    elif len(successful) >= 3 and len(verified) >= 1:
        quality_status = "partial"
    else:
        quality_status = "degraded"

    reasons = []
    if current_price is None:
        reasons.append("No fresh verified recent-trade observation is available from Binance or Coinbase.")
    if len(successful) < 3:
        reasons.append("Fewer than three of the five required timeframes produced completed-candle analysis.")
    if atr_value is None or atr_value <= 0:
        reasons.append("A positive ATR reference is unavailable.")
    if quality_status == "degraded":
        reasons.append("Overall data quality is degraded; conditional scenarios are withheld.")

    scenarios = {"bullish": None, "bearish": None}
    if not reasons:
        bull_confidence = _confidence("bullish", timeframe_rows, verified, spread)
        bear_confidence = _confidence("bearish", timeframe_rows, verified, spread)
        scenarios = {
            "bullish": _scenario("bullish", current_price, atr_value, support, resistance, bull_confidence),
            "bearish": _scenario("bearish", current_price, atr_value, support, resistance, bear_confidence),
        }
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
    for row in timeframe_rows:
        analysis = row.get("analysis") if isinstance(row.get("analysis"), dict) else {}
        timeframe_summary.append({
            "timeframe": row.get("timeframe"),
            "data_status": row.get("data_status", "unavailable"),
            "source": row.get("source", "binance"),
            "received_at": row.get("received_at"),
            "completed_candles": row.get("analysis_candle_count", analysis.get("sample_size")),
            "trend": analysis.get("trend"),
            "rsi_14": analysis.get("rsi_14"),
            "macd_histogram": analysis.get("macd_histogram"),
            "breakout": analysis.get("breakout"),
            "market_structure": analysis.get("market_structure"),
            "error": row.get("error"),
        })
    comparison = [{
        "exchange": row.get("exchange"),
        "symbol": row.get("symbol"),
        "price": _number(row.get("price")),
        "quote_currency": row.get("quote_currency"),
        "data_status": row.get("data_status", "unavailable"),
        "live_verified": row.get("live_verified") is True,
        "source_timestamp": row.get("source_timestamp"),
        "received_at": row.get("received_at"),
        "error": row.get("error"),
    } for row in exchange_observations]

    return {
        "schema_version": "1.0",
        "report_type": "deterministic_ai_ready_market_research",
        "symbol": normalized_symbol,
        "generated_at": generated_at or datetime.now(timezone.utc).isoformat(),
        "research_status": "conditional_scenarios" if not reasons else "no_opportunity",
        "research_bias": bias,
        "is_trading_signal": False,
        "execution_enabled": False,
        "current_market": {
            "price": current_price,
            "quote_currency": current.get("quote_currency") if current else None,
            "source": current.get("exchange") if current else None,
            "source_timestamp": current.get("source_timestamp") if current else None,
            "live_verified": current is not None,
            "venue_spread_pct": round(spread, 4) if spread is not None else None,
        },
        "timeframe_alignment": trend_counts,
        "timeframes": timeframe_summary,
        "exchange_comparison": comparison,
        "scenarios": scenarios,
        "data_quality": {
            "status": quality_status,
            "successful_timeframes": len(successful),
            "required_timeframes": list(TIMEFRAMES),
            "verified_recent_trade_venues": len(verified),
            "comparable_verified_venues": len(comparable_prices),
            "venue_spread_pct": round(spread, 4) if spread is not None else None,
            "reasons": reasons,
            "source_identity_preserved": True,
        },
        "confidence_methodology": {
            "is_probability": False,
            "description": "Scores are transparent rule-based evidence weights, not statistically calibrated win probabilities.",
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
            "The current reference price must be a fresh verified Binance or Coinbase recent trade; otherwise scenarios are withheld.",
            "Candlestick analysis uses completed candles only.",
        ],
    }
