"""Fail-closed, read-only Binance USD-M Futures scalping research.

This module turns explicitly sourced 1m/5m/15m Futures evidence into a
conditional research scenario. It is not an execution signal or a probability.
"""
from __future__ import annotations

from datetime import datetime, timezone
import math
import re

from app.analysis.indicators import analyze_candles, ema


_TIMEFRAMES = ("1m", "5m", "15m")
_INTERVAL_MS = {"1m": 60_000, "5m": 300_000, "15m": 900_000}
# A completed candle naturally ages by up to one full interval; allow only
# 15 seconds of transport/clock tolerance beyond that for scalping evidence.
_MAX_SOURCE_AGE_MS = {"1m": 75_000, "5m": 315_000, "15m": 915_000}
_MIN_CANDLES = 50
_MAX_RECEIPT_AGE_MS = 30_000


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


def _num(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def _age_ms(now, stamp):
    return int((now - stamp).total_seconds() * 1000) if stamp else None


def _validate_candles(rows, interval):
    if not isinstance(rows, list) or len(rows) < _MIN_CANDLES:
        return False, "insufficient_completed_candles"
    parsed = []
    for row in rows:
        if not isinstance(row, dict):
            return False, "malformed_candle"
        open_ms = row.get("open_time_ms")
        close_ms = row.get("close_time_ms")
        try:
            open_ms, close_ms = int(open_ms), int(close_ms)
        except (TypeError, ValueError, OverflowError):
            return False, "malformed_candle_timestamp"
        values = [_num(row.get(key)) for key in ("open", "high", "low", "close", "volume")]
        if any(value is None for value in values):
            return False, "non_finite_ohlcv"
        op, high, low, close, volume = values
        if min(op, high, low, close) <= 0 or volume < 0 or high < max(op, low, close) or low > min(op, high, close):
            return False, "invalid_ohlcv"
        if open_ms % _INTERVAL_MS[interval] != 0 or close_ms != open_ms + _INTERVAL_MS[interval] - 1:
            return False, "invalid_candle_boundary"
        parsed.append((open_ms, close_ms))
    if parsed != sorted(parsed):
        return False, "candle_order"
    for previous, current in zip(parsed, parsed[1:]):
        if current[0] - previous[0] != _INTERVAL_MS[interval]:
            return False, "candle_gap_or_duplicate"
        if current[1] <= previous[1]:
            return False, "candle_close_order"
    return True, None


def build_futures_scalping_report(symbol: str, snapshot: dict, generated_at: str | None = None) -> dict:
    normalized = str(symbol or "").strip().upper()
    if not re.fullmatch(r"[A-Z0-9]{5,20}", normalized) or not normalized.endswith("USDT") or len(normalized) <= 4:
        raise ValueError("Use a Binance USD-M USDT perpetual symbol such as BTCUSDT.")
    generated = _time(generated_at) if generated_at else datetime.now(timezone.utc)
    if generated is None:
        raise ValueError("generated_at must be timezone-aware ISO-8601.")

    reasons = []
    rows = snapshot.get("timeframes") if isinstance(snapshot, dict) else None
    by_tf = {}
    if isinstance(rows, list):
        for row in rows:
            if isinstance(row, dict) and row.get("timeframe") in _TIMEFRAMES:
                by_tf.setdefault(row["timeframe"], []).append(row)

    analyses = {}
    quality_rows = []
    valid_all = True
    for timeframe in _TIMEFRAMES:
        candidates = by_tf.get(timeframe, [])
        row = candidates[0] if len(candidates) == 1 else None
        candles = row.get("candles") if isinstance(row, dict) else None
        source_time = _time(row.get("source_timestamp")) if isinstance(row, dict) else None
        received = _time(row.get("received_at")) if isinstance(row, dict) else None
        source_age = _age_ms(generated, source_time)
        receipt_age = _age_ms(generated, received)
        candle_ok, candle_reason = _validate_candles(candles, timeframe)
        source_matches_latest_candle = bool(
            source_time and isinstance(candles, list) and candles
            and isinstance(candles[-1], dict)
            and _num(candles[-1].get("close_time_ms")) is not None
            and abs(source_time.timestamp() * 1000 - float(candles[-1]["close_time_ms"])) <= 1_000
        )
        valid = bool(
            isinstance(row, dict) and row.get("exchange") == "binance_futures"
            and row.get("symbol") == normalized and row.get("finality_reference") == "binance_server_time"
            and row.get("status") == "available" and candle_ok and source_matches_latest_candle
            and source_time and received and source_age is not None
            and -5_000 <= source_age <= _MAX_SOURCE_AGE_MS[timeframe]
            and receipt_age is not None and -5_000 <= receipt_age <= _MAX_RECEIPT_AGE_MS
        )
        if not valid:
            valid_all = False
            reasons.append(f"{timeframe}: " + (candle_reason or "source, freshness, symbol or server-time finality check failed"))
        analysis = None
        if valid:
            try:
                analysis = analyze_candles(candles)
                closes = [float(c["close"]) for c in candles]
                analysis["ema_9"] = ema(closes, 9)[-1]
                analysis["ema_21"] = ema(closes, 21)[-1]
                analysis["volume_ratio"] = (
                    float(candles[-1]["volume"]) /
                    (sum(float(c["volume"]) for c in candles[-21:-1]) / 20)
                    if sum(float(c["volume"]) for c in candles[-21:-1]) > 0 else None
                )
            except (ValueError, TypeError, KeyError, OverflowError):
                valid = False
                valid_all = False
                reasons.append(f"{timeframe}: indicator calculation failed")
        analyses[timeframe] = analysis if valid else None
        quality_rows.append({
            "timeframe": timeframe, "status": "available" if valid else "unavailable",
            "exchange": row.get("exchange") if isinstance(row, dict) else None,
            "symbol": row.get("symbol") if isinstance(row, dict) else normalized,
            "source": row.get("source") if isinstance(row, dict) else None,
            "source_timestamp": row.get("source_timestamp") if isinstance(row, dict) else None,
            "received_at": row.get("received_at") if isinstance(row, dict) else None,
            "source_age_ms": source_age, "receipt_age_ms": receipt_age,
            "finality_reference": row.get("finality_reference") if isinstance(row, dict) else None,
            "completed_candles": len(candles) if isinstance(candles, list) else 0,
            "reason": None if valid else (candle_reason or "source, freshness, symbol or server-time finality check failed"),
        })

    trade = snapshot.get("recent_trade") if isinstance(snapshot, dict) else None
    trade_price = _num(trade.get("price")) if isinstance(trade, dict) else None
    trade_time = _time(trade.get("source_timestamp")) if isinstance(trade, dict) else None
    trade_received = _time(trade.get("received_at")) if isinstance(trade, dict) else None
    trade_age = _age_ms(generated, trade_time)
    trade_receipt_age = _age_ms(generated, trade_received)
    trade_valid = bool(
        isinstance(trade, dict) and trade.get("exchange") == "binance_futures"
        and trade.get("symbol") == normalized and trade.get("status") == "available"
        and trade_price is not None and trade_price > 0 and trade_time and trade_received
        and trade_age is not None and -5_000 <= trade_age <= 30_000
        and trade_receipt_age is not None and -5_000 <= trade_receipt_age <= _MAX_RECEIPT_AGE_MS
    )
    if not trade_valid:
        reasons.append("A fresh same-symbol Binance USD-M Futures trade is required.")

    book = snapshot.get("order_book") if isinstance(snapshot, dict) else None
    spread_bps = _num(book.get("spread_bps")) if isinstance(book, dict) else None
    book_age = _age_ms(generated, _time(book.get("source_timestamp"))) if isinstance(book, dict) else None
    book_receipt_age = _age_ms(generated, _time(book.get("received_at"))) if isinstance(book, dict) else None
    book_valid = bool(
        isinstance(book, dict) and book.get("status") == "available"
        and book.get("exchange") == "binance_futures" and book.get("symbol") == normalized
        and spread_bps is not None and 0 <= spread_bps <= 10
        and book_age is not None and -5_000 <= book_age <= 15_000
        and book_receipt_age is not None and -5_000 <= book_receipt_age <= 30_000
    )
    if not book_valid:
        reasons.append("Fresh order-book spread at or below 10 bps is required.")

    mark = snapshot.get("mark_funding") if isinstance(snapshot, dict) else None
    mark_price = _num(mark.get("mark_price")) if isinstance(mark, dict) else None
    mark_age = _age_ms(generated, _time(mark.get("source_timestamp"))) if isinstance(mark, dict) else None
    mark_receipt_age = _age_ms(generated, _time(mark.get("received_at"))) if isinstance(mark, dict) else None
    mark_valid = bool(
        isinstance(mark, dict) and mark.get("status") == "available"
        and mark.get("exchange") == "binance_futures" and mark.get("symbol") == normalized
        and mark_price is not None and mark_price > 0
        and mark_age is not None and -5_000 <= mark_age <= 30_000
        and mark_receipt_age is not None and -5_000 <= mark_receipt_age <= 30_000
    )
    if not mark_valid or mark.get("exchange") != "binance_futures" or mark.get("symbol") != normalized:
        mark_valid = False
        reasons.append("Fresh same-symbol Binance Futures mark/funding observation is required.")

    open_interest = snapshot.get("open_interest") if isinstance(snapshot, dict) else None
    oi_data = open_interest.get("data") if isinstance(open_interest, dict) else None
    oi_value = _num(oi_data.get("openInterest")) if isinstance(oi_data, dict) else None
    oi_time = _time(open_interest.get("source_timestamp")) if isinstance(open_interest, dict) else None
    oi_received = _time(open_interest.get("received_at")) if isinstance(open_interest, dict) else None
    oi_age = _age_ms(generated, oi_time)
    oi_receipt_age = _age_ms(generated, oi_received)
    oi_valid = bool(
        isinstance(open_interest, dict) and open_interest.get("status") == "available"
        and open_interest.get("exchange") == "binance_futures" and open_interest.get("symbol") == normalized
        and isinstance(oi_data, dict) and oi_data.get("symbol") == normalized
        and oi_value is not None and oi_value > 0 and oi_time and oi_received
        and oi_age is not None and -5_000 <= oi_age <= 30_000
        and oi_receipt_age is not None and -5_000 <= oi_receipt_age <= _MAX_RECEIPT_AGE_MS
    )
    if not oi_valid:
        reasons.append("Fresh same-symbol Binance Futures open-interest evidence is required.")

    direction = None
    if valid_all and trade_valid and book_valid and mark_valid and oi_valid:
        one, five, fifteen = (analyses[t] for t in _TIMEFRAMES)
        trend_up = all(a["ema_9"] > a["ema_21"] and a["trend"] == "bullish" for a in (five, fifteen))
        trend_down = all(a["ema_9"] < a["ema_21"] and a["trend"] == "bearish" for a in (five, fifteen))
        trigger_up = one["ema_9"] > one["ema_21"] and one["macd_histogram"] > 0 and one["volume_ratio"] is not None and one["volume_ratio"] >= 1.2
        trigger_down = one["ema_9"] < one["ema_21"] and one["macd_histogram"] < 0 and one["volume_ratio"] is not None and one["volume_ratio"] >= 1.2
        if trend_up and trigger_up:
            direction = "LONG"
        elif trend_down and trigger_down:
            direction = "SHORT"
        else:
            reasons.append("The 5m/15m trend and 1m momentum/volume trigger are not aligned.")

    raw_provider_errors = snapshot.get("provider_errors", []) if isinstance(snapshot, dict) else []
    provider_errors = []
    if isinstance(raw_provider_errors, list):
        for error in raw_provider_errors:
            if not isinstance(error, dict):
                continue
            item = {
                "component": str(error.get("component") or "unknown"),
                "message": str(error.get("message") or "Upstream data unavailable"),
                "upstream_status": error.get("upstream_status"),
                "retry_after": error.get("retry_after"),
            }
            provider_errors.append(item)
            if item["upstream_status"] == 451:
                reasons.append(f"{item['component']}: Binance Futures access is region-restricted (HTTP 451); no alternate provider was used.")
            elif item["upstream_status"] == 403:
                reasons.append(f"{item['component']}: Binance Futures access was forbidden (HTTP 403); no alternate provider was used.")

    scenario = None
    if direction:
        one = analyses["1m"]
        atr_value = _num(one.get("atr_14"))
        entry = trade_price
        if atr_value is None or atr_value <= 0:
            reasons.append("A positive 1m ATR is required to calculate risk levels.")
        else:
            stop_distance = 1.2 * atr_value
            stop = entry - stop_distance if direction == "LONG" else entry + stop_distance
            targets = ([entry + stop_distance, entry + 2 * stop_distance]
                       if direction == "LONG" else
                       [entry - stop_distance, entry - 2 * stop_distance])
            if min(entry, entry - 0.15 * atr_value, stop, *targets) <= 0:
                reasons.append("Calculated levels are invalid for this market price.")
            else:
                scenario = {
                    "direction": direction, "status": "conditional",
                    "reference_price": entry, "entry_range": {
                        "low": entry - 0.15 * atr_value, "high": entry + 0.15 * atr_value,
                    },
                    "stop_loss": stop, "take_profit": targets,
                    "risk_reward": {"tp1": 1.0, "tp2": 2.0},
                    "activation_condition": "Wait for a fresh 1m candle close to confirm the aligned 5m/15m trend; do not chase an extended candle.",
                    "invalidation": "Cancel if the 1m/5m/15m alignment breaks or source freshness fails.",
                }

    if not scenario:
        direction = None
    return {
        "schema_version": "1.0", "report_type": "binance_usdm_futures_scalping_research",
        "symbol": normalized, "exchange": "binance_futures", "contract_type": "USD-M perpetual",
        "generated_at": generated.isoformat(), "signal": direction or "HOLD",
        "cache_status": snapshot.get("cache_status", "unknown") if isinstance(snapshot, dict) else "unknown",
        "cache_age_seconds": snapshot.get("cache_age_seconds") if isinstance(snapshot, dict) else None,
        "research_status": "conditional_setup" if scenario else "no_opportunity",
        "current_market": {
            "price": trade_price if trade_valid else None,
            "source_timestamp": trade.get("source_timestamp") if isinstance(trade, dict) else None,
            "received_at": trade.get("received_at") if isinstance(trade, dict) else None,
            "live_verified": trade_valid,
        },
        "scenario": scenario, "timeframes": quality_rows,
        "derivatives": {
            "mark_price": mark_price if mark_valid else None,
            "funding_rate": _num(mark.get("funding_rate")) if mark_valid and isinstance(mark, dict) else None,
            "next_funding_time": mark.get("next_funding_time") if mark_valid and isinstance(mark, dict) else None,
            "spread_bps": spread_bps if book_valid else None,
            "open_interest": oi_value if oi_valid else None,
            "open_interest_status": "available" if oi_valid else "unavailable",
            "open_interest_source_timestamp": open_interest.get("source_timestamp") if oi_valid else None,
        },
        "data_quality": {"all_required_evidence_valid": bool(valid_all and trade_valid and book_valid and mark_valid and oi_valid),
                         "reasons": reasons, "provider_errors": provider_errors},
        "is_trading_signal": False, "execution_enabled": False,
        "limitations": [
            "Research only; no account, position, leverage, margin or order endpoint is used.",
            "No win-rate or profitability claim is made; this rule set requires historical out-of-sample validation.",
            "Entry, stop and targets are indicative research levels, not executable order instructions.",
        ],
    }
