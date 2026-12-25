"""Strict same-venue Bybit Spot 1h/4h/6h research signal construction."""
from __future__ import annotations

from datetime import datetime, timezone, timedelta
import math
import re

from app.analysis.indicators import analyze_candles

TIMEFRAMES = ("1h", "4h", "6h")
INTERVAL_MS = {"1h": 3_600_000, "4h": 14_400_000, "6h": 21_600_000}
MIN_COMPLETED = 34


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


def _number(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return result if math.isfinite(result) else None


def _valid_window(market, symbol, interval, now):
    if not isinstance(market, dict):
        raise ValueError("Bybit candle response is not an object.")
    if market.get("exchange") != "bybit" or market.get("category") != "spot":
        raise ValueError("Candle venue/category does not match Bybit Spot.")
    if market.get("symbol") != symbol or market.get("timeframe") != interval:
        raise ValueError("Candle symbol or timeframe does not match the request.")
    candles = market.get("candles")
    if not isinstance(candles, list) or len(candles) < MIN_COMPLETED:
        raise ValueError(f"At least {MIN_COMPLETED} Bybit Spot candles are required.")
    received = _time(market.get("received_at"))
    server = _time(market.get("source_timestamp"))
    if received is None or server is None:
        raise ValueError("Bybit server-time or receipt timestamp is missing.")
    receipt_age = (now - received).total_seconds() * 1000
    if not -5_000 <= receipt_age <= 30_000:
        raise ValueError("Bybit candle response receipt is stale or clock-skewed.")
    server_age = (received - server).total_seconds() * 1000
    if not -5_000 <= server_age <= 30_000:
        raise ValueError("Bybit exchange server-time evidence is stale or clock-skewed.")
    reported_age = market.get("source_age_ms")
    server_ms = market.get("source_timestamp_ms")
    if (isinstance(reported_age, bool) or not isinstance(reported_age, int)
            or abs(server_age - reported_age) > 2_000
            or isinstance(server_ms, bool) or not isinstance(server_ms, int)
            or abs(int(server.timestamp() * 1000) - server_ms) > 1_000):
        raise ValueError("Bybit server-time evidence does not match its receipt timestamp or millisecond value.")

    step = INTERVAL_MS[interval]
    previous_open = None
    completed = []
    for candle in candles:
        if not isinstance(candle, dict):
            raise ValueError("Bybit candle record is malformed.")
        opened = _time(candle.get("open_time"))
        closed = _time(candle.get("close_time"))
        if opened is None or closed is None:
            raise ValueError("Bybit candle boundary timestamp is invalid.")
        opened_ms = int(opened.timestamp() * 1000)
        if opened_ms % step or int((closed - opened).total_seconds() * 1000) != step:
            raise ValueError("Bybit candle boundaries do not match the requested interval.")
        if opened > server + timedelta(seconds=5):
            raise ValueError("Bybit candle window contains a future-dated open time.")
        if previous_open is not None and opened_ms - previous_open != step:
            raise ValueError("Bybit candle history is duplicated, out of order, or missing intervals.")
        previous_open = opened_ms
        values = [_number(candle.get(k)) for k in ("open", "high", "low", "close", "volume")]
        if any(v is None for v in values) or min(values[:4]) <= 0 or values[4] < 0:
            raise ValueError("Bybit candle contains invalid OHLCV values.")
        if values[1] < max(values[0], values[2], values[3]) or values[2] > min(values[0], values[1], values[3]):
            raise ValueError("Bybit candle OHLC bounds are inconsistent.")
        if candle.get("is_closed") is not (closed <= server):
            raise ValueError("Bybit candle finality disagrees with exchange server time.")
        if candle["is_closed"]:
            completed.append(candle)
    if len(completed) < MIN_COMPLETED:
        raise ValueError(f"Only {len(completed)} completed Bybit candles are available.")
    latest_close = _time(completed[-1]["close_time"])
    age = (server - latest_close).total_seconds() * 1000
    if not -5_000 <= age <= step + 15_000:
        raise ValueError("Latest completed Bybit candle is stale or future-dated.")
    analysis = analyze_candles(completed)
    if analysis.get("completed_candles_only") is not True or analysis.get("sample_size", 0) < MIN_COMPLETED:
        raise ValueError("Indicator input did not contain enough completed candles.")
    prior_window = completed[-21:-1]
    prior_high = max(float(candle["high"]) for candle in prior_window)
    prior_low = min(float(candle["low"]) for candle in prior_window)
    return {
        "timeframe": interval, "exchange": "bybit", "symbol": symbol,
        "data_status": "available", "source": market.get("source"),
        "source_url": market.get("source_url"),
        "source_timestamp": latest_close.isoformat(),
        "server_time": server.isoformat(), "server_time_age_ms": round(server_age),
        "received_at": received.isoformat(), "receipt_age_ms": round(receipt_age),
        "completed_candles_only": True,
        "breakout_levels": {"prior_20_high": prior_high, "prior_20_low": prior_low},
        "analysis": analysis, "sample_size": analysis["sample_size"],
        "latest_completed_candle_age_ms": round(age),
    }


def _scenario(direction, price, timeframe_row, score):
    analysis = timeframe_row.get("analysis") if isinstance(timeframe_row, dict) else None
    levels = timeframe_row.get("breakout_levels") if isinstance(timeframe_row, dict) else None
    if not isinstance(analysis, dict) or not isinstance(levels, dict):
        return None
    atr = _number(analysis.get("atr_14"))
    trigger = _number(levels.get("prior_20_high" if direction == "bullish" else "prior_20_low"))
    latest_close = _number(analysis.get("latest_close"))
    if atr is None or atr <= 0 or trigger is None or trigger <= 0 or latest_close is None:
        return None
    supports = [v for v in (_number(x) for x in analysis.get("support_levels", [])) if v is not None and 0 < v < trigger]
    resistances = [v for v in (_number(x) for x in analysis.get("resistance_levels", [])) if v is not None and v > trigger]
    if direction == "bullish":
        invalidation = max(supports) if supports else trigger - .5 * atr
        targets = [trigger + 1.5 * atr, trigger + 3 * atr]
        activation_confirmed = analysis.get("breakout") == "bullish" and latest_close > trigger and price >= trigger
        activation_condition = "A completed 4h candle closes above the prior 20-candle high and the current Bybit trade remains above that trigger."
    else:
        invalidation = min(resistances) if resistances else trigger + .5 * atr
        targets = [trigger - 1.5 * atr, trigger - 3 * atr]
        activation_confirmed = analysis.get("breakout") == "bearish" and latest_close < trigger and price <= trigger
        activation_condition = "A completed 4h candle closes below the prior 20-candle low and the current Bybit trade remains below that trigger."
    risk = abs(trigger - invalidation)
    entry = [trigger - .15 * atr, trigger + .15 * atr]
    if risk <= 0 or not all(math.isfinite(x) and x > 0 for x in [trigger, invalidation, *targets, *entry]):
        return None
    return {
        "direction": direction,
        "status": "verified_actionable_setup" if activation_confirmed else "potential_setup_awaiting_confirmation",
        "entry_reference_range": {"low": entry[0], "high": entry[1], "trigger": trigger},
        "invalidation_level": invalidation, "targets": targets,
        "risk_reward": {"target_1": round(abs(targets[0]-trigger)/risk, 3), "target_2": round(abs(targets[1]-trigger)/risk, 3)},
        "activation_condition": activation_condition,
        "activation_evidence": {
            "confirmed": activation_confirmed,
            "timeframe": "4h",
            "completed_candle_close": latest_close,
            "completed_candle_timestamp": timeframe_row.get("source_timestamp"),
            "prior_20_candle_trigger": trigger,
            "current_trade_price": price,
        },
        "evidence_strength": {"score": score, "label": "strong" if score >= 85 else "moderate", "meaning": "Evidence weight only; not a probability, win rate, or historical validation."},
        "historical_validation": {"status": "not_performed", "meaning": "No backtest or out-of-sample validation has been run; no profitability or reliability claim is made."},
        "methodology": "Levels use a fresh Bybit Spot trade, completed 4h ATR and the prior 20 completed 4h candle range. A directional signal is actionable only after a completed 4h breakout close and a current trade that remains beyond the trigger. No orders are placed.",
    }

def build_bybit_signal_report(symbol, markets, trade, generated_at=None):
    normalized = str(symbol or "").strip().upper()
    if not re.fullmatch(r"[A-Z0-9]{5,30}", normalized) or not normalized.endswith(("USDT", "USDC", "USD")):
        raise ValueError("Use a supported Bybit Spot quote pair such as BTCUSDT.")
    generated = _time(generated_at) if generated_at else datetime.now(timezone.utc)
    if generated is None:
        raise ValueError("generated_at must be timezone-aware ISO-8601.")
    rows, reasons = [], []
    for interval in TIMEFRAMES:
        try:
            market = markets.get(interval) if isinstance(markets, dict) else None
            row = _valid_window(market, normalized, interval, generated)
        except (ValueError, TypeError, KeyError) as exc:
            row = {"timeframe": interval, "exchange": "bybit", "symbol": normalized,
                   "data_status": "unavailable", "completed_candles_only": False,
                   "analysis": None, "error": str(exc)}
            reasons.append(f"{interval}: {exc}")
        rows.append(row)

    trade = trade if isinstance(trade, dict) else {}
    event, received = _time(trade.get("source_timestamp")), _time(trade.get("received_at"))
    event_age = (generated-event).total_seconds()*1000 if event else None
    receipt_age = (generated-received).total_seconds()*1000 if received else None
    event_receipt = (received-event).total_seconds()*1000 if received and event else None
    price = _number(trade.get("price"))
    trade_valid = bool(
        trade.get("exchange") == "bybit" and trade.get("category") == "spot"
        and trade.get("symbol") == normalized
        and trade.get("data_status") == "verified_recent_trade" and trade.get("live_verified") is True
        and price is not None and price > 0 and event is not None and received is not None
        and event_age is not None and -5_000 <= event_age <= 30_000
        and receipt_age is not None and -5_000 <= receipt_age <= 30_000
        and event_receipt is not None and -5_000 <= event_receipt <= 30_000
    )
    if not trade_valid:
        reasons.append("A fresh, event-time-verified Bybit Spot trade for the same symbol is required.")
    all_valid = all(row.get("data_status") == "available" for row in rows)
    signal, direction = "HOLD", None
    setup_classification = "insufficient_data"
    selected_actionable = False
    selected_score = -1
    evidence, scenarios = {}, {"bullish": None, "bearish": None}
    if all_valid and trade_valid:
        setup_classification = "no_trade"
        rows_by_timeframe = {row["timeframe"]: row for row in rows}
        analyses = {tf: row["analysis"] for tf, row in rows_by_timeframe.items()}
        for candidate, trend, rsi_test, macd_test, breakout, structure in (
            ("bullish", "bullish", lambda x: 50 < x < 75, lambda x: x > 0, "bullish", "higher_highs_higher_lows"),
            ("bearish", "bearish", lambda x: 25 < x < 50, lambda x: x < 0, "bearish", "lower_highs_lower_lows"),
        ):
            trend_votes = sum(analyses[tf].get("trend") == trend for tf in TIMEFRAMES)
            momentum_votes = sum(
                int((v := _number(analyses[tf].get("rsi_14"))) is not None and rsi_test(v))
                + int((m := _number(analyses[tf].get("macd_histogram"))) is not None and macd_test(m))
                for tf in TIMEFRAMES
            )
            support = sum(analyses[tf].get("breakout") == breakout or analyses[tf].get("market_structure") == structure for tf in ("4h", "6h"))
            opposition = sum(
                analyses[tf].get("breakout") == ("bearish" if candidate == "bullish" else "bullish")
                or analyses[tf].get("market_structure") == ("lower_highs_lower_lows" if candidate == "bullish" else "higher_highs_higher_lows")
                for tf in ("4h", "6h")
            )
            score = round(30*trend_votes/3 + 30*momentum_votes/6 + 20*support/2 + 20)
            evidence[candidate] = {"trend_votes": trend_votes, "momentum_votes": momentum_votes,
                "structure_confirmations": support, "structure_conflicts": opposition, "score": score}
            if trend_votes == 3 and momentum_votes >= 5 and support >= 1 and opposition == 0:
                candidate_scenario = _scenario(candidate, price, rows_by_timeframe["4h"], score)
                if candidate_scenario:
                    scenarios[candidate] = candidate_scenario
                    candidate_actionable = candidate_scenario["activation_evidence"]["confirmed"]
                    if (direction is None or (candidate_actionable and not selected_actionable)
                            or (candidate_actionable == selected_actionable and score > selected_score)):
                        direction = candidate
                        selected_actionable = candidate_actionable
                        selected_score = score
        if direction and selected_actionable:
            signal = "BUY" if direction == "bullish" else "SELL"
            setup_classification = "verified_actionable_setup"
        elif direction:
            setup_classification = "potential_setup_awaiting_confirmation"
            reasons.append("Trend and momentum align, but the completed 4h breakout trigger is not confirmed.")
        else:
            reasons.append("The three timeframes do not meet the trend, momentum and structure alignment rules.")

    return {
        "schema_version": "1.0", "report_type": "bybit_spot_1h_4h_6h_conditional_signal",
        "symbol": normalized, "exchange": "bybit", "product_type": "spot",
        "generated_at": generated.isoformat(), "timeframes_used": list(TIMEFRAMES),
        "research_status": setup_classification, "setup_classification": setup_classification,
        "historical_validation": {"status": "not_performed", "meaning": "No backtest or out-of-sample validation has been run; no profitability or reliability claim is made."},
        "signal": signal, "signal_direction": direction,
        "current_market": {"price": price if trade_valid else None, "exchange": "bybit",
            "source": trade.get("source") if trade_valid else None,
            "source_url": trade.get("source_url") if trade_valid else None,
            "source_timestamp": trade.get("source_timestamp") if trade_valid else None,
            "received_at": trade.get("received_at") if trade_valid else None,
            "live_verified": trade_valid, "freshness_age_ms": round(event_age) if event_age is not None else None,
            "receipt_age_ms": round(receipt_age) if receipt_age is not None else None},
        "timeframes": rows, "evidence": evidence, "scenarios": scenarios,
        "data_quality": {"candle_coverage": "complete" if all_valid else "incomplete",
            "trade_reference": "fresh_verified" if trade_valid else "unavailable_or_stale",
            "reasons": reasons, "source": "Bybit Spot OHLCV 1h/4h/6h and fresh Bybit Spot recent trade."},
        "is_trading_signal": False, "execution_enabled": False,
        "limitations": [
            "Research only; no orders are placed and this is not a prediction, probability or win-rate estimate.",
            "BUY/SELL research signals require the completed 4h candle trigger and current trade to remain beyond it; no historical validation is available.",
            "All candles and the recent trade must come from Bybit Spot for the exact same symbol.",
            "Any stale, incomplete, malformed, mixed-venue or insufficient evidence forces HOLD.",
        ],
    }
