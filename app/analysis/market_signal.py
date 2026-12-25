"""Public, read-only three-timeframe signal scenarios.

Requires complete Binance Spot candles for 1h, 4h and 1d plus a fresh
event-time-verified Binance trade. Scores are evidence weights, not
probabilities. No executable orders are created.
"""
from __future__ import annotations

from datetime import datetime, timezone
import math
import re

TIMEFRAMES = ("1h", "4h", "1d")
_INTERVAL_MS = {"1h": 3_600_000, "4h": 14_400_000, "1d": 86_400_000}
_REQUIRED_CANDLES = 34
# The newest completed candle closed less than one interval ago. The grace
# covers the 15-second candle cache and provider publication delay.
_CANDLE_GRACE_MS = 60_000


def _number(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return parsed if math.isfinite(parsed) else None


def _levels(value):
    """True when every support/resistance entry is a positive finite number."""
    return isinstance(value, list) and all(
        not isinstance(x, str) and (number := _number(x)) is not None and number > 0
        for x in value
    )


def _time(value):
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        return None
    return parsed.astimezone(timezone.utc)


def _quote(symbol):
    for quote in ("USDT", "USDC", "BUSD", "FDUSD", "USD"):
        if symbol.endswith(quote) and len(symbol) > len(quote):
            return quote
    return None


def _scenario(direction, price, atr, analysis, score):
    # Indicator pivots are calculated against the last completed candle close,
    # while price is the newer verified trade. Re-filter against that trade so
    # a stale pivot cannot put a BUY stop above spot or a SELL stop below spot.
    support = [v for v in (_number(x) for x in (analysis.get("support_levels") or [])) if v is not None and 0 < v < price]
    resistance = [v for v in (_number(x) for x in (analysis.get("resistance_levels") or [])) if v is not None and v > price]
    if direction == "bullish":
        trigger = min(resistance) if resistance else price + 0.5 * atr
        invalidation = max(support) if support else price - 0.5 * atr
        target_1, target_2 = trigger + 1.5 * atr, trigger + 3.0 * atr
        activation = "A completed 4h candle closes above the reference trigger."
    else:
        trigger = max(support) if support else price - 0.5 * atr
        invalidation = min(resistance) if resistance else price + 0.5 * atr
        target_1, target_2 = trigger - 1.5 * atr, trigger - 3.0 * atr
        activation = "A completed 4h candle closes below the reference trigger."
    risk = abs(trigger - invalidation)
    entry_low, entry_high = trigger - 0.15 * atr, trigger + 0.15 * atr
    if risk <= 0 or not all(math.isfinite(v) and v > 0 for v in (trigger, invalidation, target_1, target_2, entry_low, entry_high)):
        return None
    return {
        "direction": direction, "status": "conditional",
        "entry_reference_range": {"low": entry_low, "high": entry_high, "trigger": trigger},
        "invalidation_level": invalidation, "targets": [target_1, target_2],
        "risk_reward": {"target_1": round(abs(target_1-trigger)/risk, 3), "target_2": round(abs(target_2-trigger)/risk, 3)},
        "activation_condition": activation,
        "confidence": {"score": score, "label": "high" if score >= 85 else "moderate", "meaning": "Evidence-weight score; not a probability or win rate."},
        "methodology": "Reference levels use the latest verified trade, completed 4h ATR and the nearest available 4h pivot. The scenario remains inactive until its completed-4h-candle trigger is met.",
    }


def build_market_signal_report(symbol: str, market_report: dict, generated_at: str | None = None) -> dict:
    normalized = str(symbol or "").strip().upper()
    if not re.fullmatch(r"[A-Z0-9]{5,30}", normalized) or not _quote(normalized):
        raise ValueError("Use a supported quote pair such as BTCUSDT, ETHUSDC or BTCUSD.")
    generated = _time(generated_at) if generated_at else datetime.now(timezone.utc)
    if generated is None:
        raise ValueError("generated_at must be an ISO-8601 timestamp with timezone.")

    rows = market_report.get("timeframes") if isinstance(market_report, dict) else None
    rows = rows if isinstance(rows, list) else []
    by_interval = {}
    duplicates = set()
    for row in rows:
        if isinstance(row, dict) and row.get("timeframe") in TIMEFRAMES:
            interval = row["timeframe"]
            if interval in by_interval:
                duplicates.add(interval)
                by_interval.pop(interval, None)
            elif interval not in duplicates:
                by_interval[interval] = row

    normalized_rows, reasons = [], []
    all_valid = True
    for interval in TIMEFRAMES:
        row = by_interval.get(interval)
        analysis = row.get("analysis") if isinstance(row, dict) else None
        source_time = _time(row.get("source_timestamp")) if isinstance(row, dict) else None
        received_time = _time(row.get("received_at")) if isinstance(row, dict) else None
        sample = _number(analysis.get("sample_size")) if isinstance(analysis, dict) else None
        age_ms = (generated - source_time).total_seconds() * 1000 if source_time else None
        receipt_age_ms = (generated - received_time).total_seconds() * 1000 if received_time else None
        event_to_receipt_ms = (received_time - source_time).total_seconds() * 1000 if received_time and source_time else None
        valid = bool(
            isinstance(row, dict) and row.get("exchange") == "binance" and row.get("symbol") == normalized
            and row.get("completion_time_reference") == "exchange_server_time"
            and row.get("completed_candles_only") is True and isinstance(analysis, dict)
            and analysis.get("completed_candles_only") is True and sample is not None and sample >= _REQUIRED_CANDLES
            and sample.is_integer()
            and _levels(analysis.get("support_levels")) and _levels(analysis.get("resistance_levels"))
            and row.get("candle_continuity") == "verified"
            and source_time is not None and received_time is not None and age_ms is not None
            and -5_000 <= age_ms <= _INTERVAL_MS[interval] + _CANDLE_GRACE_MS
            and receipt_age_ms is not None and -5_000 <= receipt_age_ms <= 30_000
            and event_to_receipt_ms is not None and -5_000 <= event_to_receipt_ms <= _INTERVAL_MS[interval] + _CANDLE_GRACE_MS
        )
        if not valid:
            all_valid = False
            reasons.append(f"{interval} requires at least {_REQUIRED_CANDLES} recent completed Binance Spot candles with matching symbol and source timestamps.")
            if isinstance(row, dict) and row.get("insufficient_evidence") is True:
                reasons.append(f"{interval}: {row.get('error')}")
            # Only fetched candle windows carry a completion reference.
            if (isinstance(row, dict) and "completion_time_reference" in row
                    and row["completion_time_reference"] != "exchange_server_time"):
                reasons.append(f"{interval} candle completion was not verified against Binance server time.")
            if isinstance(row, dict) and row.get("restricted_provider") is True:
                reasons.append(
                    f"{interval} was unavailable after Binance HTTP {row.get('upstream_status')}; "
                    "alternate-provider fallback was suppressed."
                )
        normalized_rows.append({
            "timeframe": interval,
            "exchange": row.get("exchange") if isinstance(row, dict) else None,
            "symbol": row.get("symbol") if isinstance(row, dict) else normalized,
            "source": row.get("source") if isinstance(row, dict) else None,
            "source_url": row.get("source_url") if isinstance(row, dict) else None,
            "source_timestamp": row.get("source_timestamp") if isinstance(row, dict) else None,
            "received_at": row.get("received_at") if isinstance(row, dict) else None,
            "completion_time_reference": row.get("completion_time_reference") if isinstance(row, dict) else None,
            "completion_time_timestamp": row.get("completion_time_timestamp") if isinstance(row, dict) else None,
            "error": row.get("error") if isinstance(row, dict) else None,
            "upstream_status": row.get("upstream_status") if isinstance(row, dict) else None,
            "retry_after": row.get("retry_after") if isinstance(row, dict) else None,
            "restricted_provider": row.get("restricted_provider") is True if isinstance(row, dict) else False,
            "deadline_exceeded": row.get("deadline_exceeded") is True if isinstance(row, dict) else False,
            "completed_candles_only": row.get("completed_candles_only") is True if isinstance(row, dict) else False,
            "sample_size": int(sample) if sample is not None else 0,
            "analysis": analysis if valid else None,
            "data_status": "available" if valid else "unavailable",
            "candle_age_ms": round(age_ms) if age_ms is not None else None,
            "receipt_age_ms": round(receipt_age_ms) if receipt_age_ms is not None else None,
            "event_to_receipt_ms": round(event_to_receipt_ms) if event_to_receipt_ms is not None else None,
            "error": None if valid else (row.get("error") if isinstance(row, dict) else None),
        })

    trade = market_report.get("market_observation") if isinstance(market_report, dict) else None
    trade = trade if isinstance(trade, dict) else {}
    trade_time, trade_received = _time(trade.get("source_timestamp")), _time(trade.get("received_at"))
    trade_age_ms = (generated - trade_time).total_seconds() * 1000 if trade_time else None
    trade_receipt_age_ms = (generated - trade_received).total_seconds() * 1000 if trade_received else None
    trade_event_to_receipt_ms = (trade_received - trade_time).total_seconds() * 1000 if trade_received and trade_time else None
    price = _number(trade.get("price"))
    trade_valid = bool(
        isinstance(market_report, dict) and market_report.get("exchange") == "binance"
        and market_report.get("fallback_used") is False and market_report.get("symbol") == normalized
        and trade.get("exchange") == "binance" and trade.get("symbol") == normalized
        and trade.get("data_status") == "verified_recent_trade" and trade.get("live_verified") is True
        and price is not None and price > 0 and trade_time is not None and trade_received is not None
        and trade_age_ms is not None and -5_000 <= trade_age_ms <= 30_000
        and trade_receipt_age_ms is not None and -5_000 <= trade_receipt_age_ms <= 30_000
        and trade_event_to_receipt_ms is not None and -5_000 <= trade_event_to_receipt_ms <= 30_000
    )
    if not trade_valid:
        reasons.append("A fresh event-time-verified Binance trade for the same pair is required, with a recent receipt and consistent event/receipt timestamps; ticker or candle receipt time is not a substitute.")

    signal, direction = "HOLD", None
    evidence, scenarios = {}, {"bullish": None, "bearish": None}
    restricted = isinstance(market_report, dict) and market_report.get("restricted_provider") is True
    deadline_exceeded = isinstance(market_report, dict) and market_report.get("request_deadline_exceeded") is True
    if restricted:
        reasons.append("Binance reported an access or rate restriction, so no directional signal is eligible.")
    if deadline_exceeded:
        reasons.append("The aggregate request deadline expired before all required market evidence was safely obtained.")
    if all_valid and trade_valid and not restricted and not deadline_exceeded:
        analyses = {row["timeframe"]: row["analysis"] for row in normalized_rows}
        candidates = (
            ("bullish", "bullish", lambda x: 50 < x < 75, lambda x: x > 0, "bullish", "higher_highs_higher_lows"),
            ("bearish", "bearish", lambda x: 25 < x < 50, lambda x: x < 0, "bearish", "lower_highs_lower_lows"),
        )
        for candidate, trend, rsi_test, macd_test, breakout, structure in candidates:
            trend_votes = sum(analyses[tf].get("trend") == trend for tf in TIMEFRAMES)
            momentum_votes = 0
            for tf in TIMEFRAMES:
                rsi_value = _number(analyses[tf].get("rsi_14"))
                macd_value = _number(analyses[tf].get("macd_histogram"))
                momentum_votes += int(rsi_value is not None and rsi_test(rsi_value))
                momentum_votes += int(macd_value is not None and macd_test(macd_value))
            support = sum(analyses[tf].get("breakout") == breakout or analyses[tf].get("market_structure") == structure for tf in ("4h", "1d"))
            opposition = sum(
                analyses[tf].get("breakout") == ("bearish" if candidate == "bullish" else "bullish")
                or analyses[tf].get("market_structure") == ("lower_highs_lower_lows" if candidate == "bullish" else "higher_highs_higher_lows")
                for tf in ("4h", "1d")
            )
            score = round(30*trend_votes/3 + 30*momentum_votes/6 + 20*support/2 + 20)
            evidence[candidate] = {
                "trend_votes": trend_votes, "momentum_votes": momentum_votes,
                "structure_confirmations": support, "structure_conflicts": opposition, "score": score,
                "components": {
                    "timeframe_trend_alignment_points": round(30*trend_votes/3, 2),
                    "momentum_confirmation_points": round(30*momentum_votes/6, 2),
                    "market_structure_points": round(20*support/2, 2),
                    "verified_trade_and_data_completeness_points": 20,
                },
            }
            atr_value = _number(analyses["4h"].get("atr_14"))
            if trend_votes == 3 and momentum_votes >= 5 and support >= 1 and opposition == 0 and atr_value is not None and atr_value > 0:
                scenario = _scenario(candidate, price, atr_value, analyses["4h"], score)
                if scenario and (direction is None or score > evidence[direction]["score"]):
                    scenarios[candidate] = scenario
                    direction = candidate
        if direction:
            signal = "BUY" if direction == "bullish" else "SELL"
        else:
            reasons.append("The three timeframes do not meet the trend, momentum and market-structure alignment rules.")

    return {
        "schema_version": "1.0", "report_type": "three_timeframe_conditional_market_signal",
        "symbol": normalized, "exchange": "binance", "product_type": "spot",
        "generated_at": generated.isoformat(),
        "research_status": "conditional_scenario" if direction else "no_opportunity",
        "signal": signal, "signal_direction": direction,
        "current_market": {
            "price": price if trade_valid else None, "quote_currency": _quote(normalized),
            "exchange": "binance", "source": trade.get("source") if trade_valid else None,
            "source_url": trade.get("source_url") if trade_valid else None,
            "source_timestamp": trade.get("source_timestamp") if trade_valid else None,
            "received_at": trade.get("received_at") if trade_valid else None,
            "live_verified": trade_valid, "freshness_age_ms": round(trade_age_ms) if trade_age_ms is not None else None,
            "receipt_age_ms": round(trade_receipt_age_ms) if trade_receipt_age_ms is not None else None,
            "event_to_receipt_ms": round(trade_event_to_receipt_ms) if trade_event_to_receipt_ms is not None else None,
        },
        "timeframes": normalized_rows, "evidence": evidence, "scenarios": scenarios,
        "data_quality": {
            "candle_coverage": "complete" if all_valid else "incomplete",
            "trade_reference": "fresh_verified" if trade_valid else "unavailable_or_stale",
            "reasons": reasons,
            "fallback_used": market_report.get("fallback_used") is True if isinstance(market_report, dict) else False,
            "restricted_provider": market_report.get("restricted_provider") is True if isinstance(market_report, dict) else False,
            "server_time_error": market_report.get("server_time_error") if isinstance(market_report, dict) else None,
            "source": "Binance Spot OHLCV plus a separate fresh Binance public trade event.",
        },
        "is_trading_signal": False, "execution_enabled": False,
        "limitations": [
            "This is a deterministic research scenario, not a prediction, probability, win-rate estimate or personalized recommendation.",
            "A BUY or SELL scenario is conditional and remains inactive until its completed 4h candle trigger is met.",
            "Only 1h, 4h and 1d Binance Spot candles are used; mixed-venue fallback data is ineligible.",
            "A fresh Binance public trade is required for the reference price; candle close or ticker receipt time is not substituted.",
            "No account endpoints, API keys, order placement or automated trading are used.",
        ],
    }
