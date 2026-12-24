"""Four-hour research signal creation and outcome evaluation.

Signals are conditional research records only. No order execution is supported.
"""
from __future__ import annotations

import hashlib
from datetime import datetime, timedelta, timezone


def _parse_datetime(value):
    if not isinstance(value, str) or not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _number(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return result if result == result and abs(result) != float("inf") else None


def build_research_signal(report, *, generated_at=None, expiry_hours=4, min_confidence=60):
    """Convert an analyst report into a bullish, bearish, neutral or no-opportunity record."""
    now = _parse_datetime(generated_at) if generated_at else datetime.now(timezone.utc)
    if now is None:
        raise ValueError("generated_at must be an ISO-8601 timestamp")
    if now.tzinfo is None:
        raise ValueError("generated_at must include a timezone")
    if not isinstance(expiry_hours, (int, float)) or isinstance(expiry_hours, bool) or expiry_hours <= 0:
        raise ValueError("expiry_hours must be positive")
    expires_at = now + timedelta(hours=expiry_hours)
    bias = report.get("research_bias")
    quality = (report.get("data_quality") or {}).get("status", "degraded")
    reasons = list(report.get("no_opportunity_reasons") or [])
    direction = "neutral"
    scenario = None
    confidence = 0
    if report.get("research_status") != "conditional_scenarios":
        direction = "no_opportunity"
    elif quality not in ("verified", "partial"):
        direction = "no_opportunity"
        reasons.append("Data quality is insufficient for a research signal.")
    elif bias in ("bullish_research_bias", "bearish_research_bias"):
        candidate = "bullish" if bias.startswith("bullish") else "bearish"
        scenario = (report.get("scenarios") or {}).get(candidate)
        confidence = _number((scenario or {}).get("confidence", {}).get("score")) or 0
        if scenario and confidence >= min_confidence:
            direction = candidate
        else:
            direction = "neutral"
            scenario = None
            reasons.append("Directional evidence did not meet the configured confidence threshold.")
    else:
        reasons.append("No directional research bias was established.")
    status = "active" if direction in ("bullish", "bearish") else direction
    payload = {
        "symbol": report.get("symbol"),
        "generated_at": now.astimezone(timezone.utc).isoformat(),
        "direction": direction,
        "confidence_score": round(confidence),
        "entry_reference_range": (scenario or {}).get("entry_reference_range"),
        "invalidation_level": (scenario or {}).get("invalidation_level"),
        "targets": (scenario or {}).get("targets"),
    }
    signal_id = hashlib.sha256(
        (str(payload["symbol"]) + "|" + payload["generated_at"] + "|" + direction).encode("utf-8")
    ).hexdigest()[:24]
    return {
        "schema_version": "1.0",
        "signal_id": signal_id,
        "signal_type": "four_hour_research_signal",
        "symbol": report.get("symbol"),
        "direction": direction,
        "status": status,
        "generated_at": now.astimezone(timezone.utc).isoformat(),
        "expires_at": expires_at.astimezone(timezone.utc).isoformat(),
        "confidence_score": round(confidence),
        "confidence_is_probability": False,
        "entry_reference_range": (scenario or {}).get("entry_reference_range"),
        "invalidation_level": (scenario or {}).get("invalidation_level"),
        "targets": (scenario or {}).get("targets"),
        "risk_reward": (scenario or {}).get("risk_reward"),
        "source_report_generated_at": report.get("generated_at"),
        "current_market": report.get("current_market"),
        "data_quality": report.get("data_quality"),
        "timeframes": report.get("timeframes"),
        "no_opportunity_reasons": reasons,
        "outcome": {"status": "pending", "r_multiple": None, "evaluated_at": None},
        "is_trading_signal": False,
        "execution_enabled": False,
        "methodology": "Research-only four-hour record derived from the deterministic analyst report. No trade is placed. The record expires after the configured horizon.",
    }


def evaluate_research_signal(signal, candles, *, evaluated_at=None):
    """Evaluate a signal against completed 4h candles; ambiguous intrabar order is not guessed."""
    result = dict(signal)
    outcome = dict(signal.get("outcome") or {})
    if signal.get("status") != "active" or signal.get("direction") not in ("bullish", "bearish"):
        result["outcome"] = {**outcome, "status": signal.get("status", "not_active")}
        return result
    now = _parse_datetime(evaluated_at) if evaluated_at else datetime.now(timezone.utc)
    start = _parse_datetime(signal.get("generated_at"))
    expiry = _parse_datetime(signal.get("expires_at"))
    if now is None or start is None or expiry is None:
        result["outcome"] = {**outcome, "status": "evaluation_time_unavailable"}
        return result
    entry = _number((signal.get("entry_reference_range") or {}).get("trigger"))
    invalidation = _number(signal.get("invalidation_level"))
    targets = signal.get("targets") or []
    target_1 = _number(targets[0]) if len(targets) > 0 else None
    target_2 = _number(targets[1]) if len(targets) > 1 else None
    if None in (entry, invalidation, target_1, target_2):
        result["outcome"] = {**outcome, "status": "invalid_signal_levels"}
        return result
    ordered = sorted(
        (candle for candle in (candles or []) if isinstance(candle, dict) and candle.get("is_closed") is True),
        key=lambda candle: _parse_datetime(candle.get("close_time") or candle.get("open_time")) or datetime.max.replace(tzinfo=timezone.utc),
    )
    for candle in ordered:
        candle_time = _parse_datetime(candle.get("close_time") or candle.get("open_time"))
        if candle_time is None or candle_time <= start or candle_time > min(now, expiry):
            continue
        high, low = _number(candle.get("high")), _number(candle.get("low"))
        if high is None or low is None:
            continue
        if signal["direction"] == "bullish":
            stop_hit, target_1_hit, target_2_hit = low <= invalidation, high >= target_1, high >= target_2
        else:
            stop_hit, target_1_hit, target_2_hit = high >= invalidation, low <= target_1, low <= target_2
        if stop_hit and (target_1_hit or target_2_hit):
            status, multiple = "ambiguous_intrabar", None
        elif stop_hit:
            status, multiple = "invalidated", -1.0
        elif target_2_hit:
            status, multiple = "target_2_hit", 3.0
        elif target_1_hit:
            status, multiple = "target_1_hit", 1.5
        else:
            continue
        result["outcome"] = {
            "status": status,
            "r_multiple": multiple,
            "evaluated_at": now.astimezone(timezone.utc).isoformat(),
            "outcome_candle_time": candle_time.astimezone(timezone.utc).isoformat(),
            "bars_evaluated": sum(
                1 for item in ordered
                if (t := _parse_datetime(item.get("close_time") or item.get("open_time"))) is not None
                and start < t <= candle_time
            ),
        }
        return result
    status = "expired_unresolved" if now >= expiry else "pending"
    result["outcome"] = {
        "status": status,
        "r_multiple": None,
        "evaluated_at": now.astimezone(timezone.utc).isoformat(),
        "bars_evaluated": sum(
            1 for item in ordered
            if (t := _parse_datetime(item.get("close_time") or item.get("open_time"))) is not None
            and start < t <= min(now, expiry)
        ),
    }
    return result


def summarize_signal_performance(signals):
    """Summarize evaluated records without treating unresolved/ambiguous rows as wins or losses."""
    records = list(signals or [])
    counts = {}
    for signal in records:
        status = (signal.get("outcome") or {}).get("status", "pending")
        counts[status] = counts.get(status, 0) + 1
    wins = counts.get("target_1_hit", 0) + counts.get("target_2_hit", 0)
    losses = counts.get("invalidated", 0)
    resolved = wins + losses
    multiples = [
        _number((signal.get("outcome") or {}).get("r_multiple"))
        for signal in records
    ]
    multiples = [value for value in multiples if value is not None]
    return {
        "total_records": len(records),
        "outcome_counts": counts,
        "decisive_outcomes": resolved,
        "wins": wins,
        "losses": losses,
        "win_rate_pct": round(wins / resolved * 100, 2) if resolved else None,
        "average_r_multiple": round(sum(multiples) / len(multiples), 3) if multiples else None,
        "ambiguous_excluded_from_win_rate": counts.get("ambiguous_intrabar", 0),
        "unresolved_excluded_from_win_rate": counts.get("pending", 0) + counts.get("expired_unresolved", 0),
        "is_backtested_probability": False,
    }
