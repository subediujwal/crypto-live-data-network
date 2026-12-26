"""Point-in-time backtester for the provisional Binance USD-M Futures ruleset.

This module consumes caller-supplied historical candles only. It has no network
access and never places orders. Funding and liquidation are explicitly omitted.
"""
from __future__ import annotations

from bisect import bisect_right
from copy import deepcopy
import math
from typing import Any, Iterable

from app.analysis.futures_quant_indicators import compute_futures_indicators
from app.analysis.futures_signal_eligibility import (
    REQUIRED_TIMEFRAMES,
    RULESET_VERSION,
    evaluate_futures_research_signal,
)

INTERVAL_MS = {"15m": 900_000, "1h": 3_600_000, "4h": 14_400_000}
EXECUTION_INTERVAL = "15m"
EXECUTION_MODEL_VERSION = "usdm-mtf-candidate-v2-execution-v2"
MIN_HISTORY_BARS = 35
MAX_HISTORICAL_BARS = 5_000


def _finite(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def _normalize_funding_events(events: Iterable[dict] | None, symbol: str) -> tuple[list[dict], str]:
    if events is None:
        return [], "not_supplied"
    raw_events = list(events)
    if not raw_events:
        return [], "empty_unverified"
    normalized = []
    previous_time = None
    for index, event in enumerate(raw_events):
        if not isinstance(event, dict):
            raise ValueError(f"funding event {index} must be an object")
        event_symbol = str(event.get("symbol", symbol)).strip().upper()
        if event_symbol != symbol:
            raise ValueError(f"funding event {index} symbol does not match backtest symbol")
        stamp = event.get("funding_time_ms", event.get("fundingTime"))
        if isinstance(stamp, bool) or not isinstance(stamp, int) or stamp <= 0:
            raise ValueError(f"funding event {index} has an invalid funding timestamp")
        rate = _finite(event.get("funding_rate", event.get("fundingRate")))
        mark = _finite(event.get("mark_price", event.get("markPrice")))
        if rate is None or mark is None or mark <= 0:
            raise ValueError(f"funding event {index} requires a finite rate and positive mark price")
        if previous_time is not None and stamp <= previous_time:
            raise ValueError("funding events must be strictly increasing with no duplicate timestamps")
        normalized.append({"funding_time_ms": stamp, "funding_rate": rate, "mark_price": mark})
        previous_time = stamp
    return normalized, "provided_completeness_unverified"


def validate_historical_candles(
    rows: Any,
    interval: str,
    *,
    min_bars: int = MIN_HISTORY_BARS,
) -> tuple[list[dict], dict]:
    """Strictly validate closed, contiguous historical OHLCV without repair."""
    if interval not in INTERVAL_MS:
        raise ValueError("interval must be one of 15m, 1h, or 4h")
    if isinstance(min_bars, bool) or not isinstance(min_bars, int) or min_bars < 2:
        raise ValueError("min_bars must be an integer >= 2")
    if not isinstance(rows, list):
        return [], {"status": "invalid_data", "reasons": ["candles_not_list"], "bars": 0}

    if len(rows) > MAX_HISTORICAL_BARS:
        return [], {
            "status": "history_limit_exceeded",
            "bars_received": len(rows),
            "maximum_bars": MAX_HISTORICAL_BARS,
            "reasons": ["history_limit_exceeded_to_bound_point_in_time_compute_cost"],
        }

    step = INTERVAL_MS[interval]
    normalized: list[dict] = []
    reasons: list[str] = []
    excluded_incomplete = 0
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            reasons.append(f"row_{index}_not_object")
            continue
        if row.get("is_closed") is not True:
            if index == len(rows) - 1:
                excluded_incomplete += 1
                continue
            reasons.append(f"row_{index}_not_closed")
            continue

        open_ms = row.get("open_time_ms")
        close_ms = row.get("close_time_ms")
        if (
            isinstance(open_ms, bool) or not isinstance(open_ms, int) or open_ms <= 0
            or isinstance(close_ms, bool) or not isinstance(close_ms, int) or close_ms <= 0
        ):
            reasons.append(f"row_{index}_invalid_timestamp")
            continue
        values = {key: _finite(row.get(key)) for key in ("open", "high", "low", "close", "volume")}
        if any(value is None for value in values.values()):
            reasons.append(f"row_{index}_invalid_ohlcv")
            continue
        opened, high, low, close, volume = (
            values["open"], values["high"], values["low"], values["close"], values["volume"]
        )
        if (
            min(opened, high, low, close) <= 0
            or volume < 0
            or high < max(opened, close, low)
            or low > min(opened, close, high)
            or open_ms % step != 0
            or close_ms != open_ms + step - 1
        ):
            reasons.append(f"row_{index}_invalid_ohlc_or_interval")
            continue
        normalized.append({
            **row,
            "open_time_ms": open_ms,
            "close_time_ms": close_ms,
            **values,
            "is_closed": True,
        })

    for index in range(1, len(normalized)):
        previous, current = normalized[index - 1], normalized[index]
        delta = current["open_time_ms"] - previous["open_time_ms"]
        if delta <= 0:
            reasons.append("duplicate_or_out_of_order_candles")
            break
        if delta != step:
            reasons.append("missing_or_misaligned_candle_interval")
            break

    status = "invalid_data" if reasons else (
        "insufficient_history" if len(normalized) < min_bars else "valid"
    )
    if status == "insufficient_history":
        reasons.append("insufficient_history")
    return normalized, {
        "status": status,
        "bars_received": len(rows),
        "completed_bars": len(normalized),
        "excluded_incomplete_final_bars": excluded_incomplete,
        "required_bars": min_bars,
        "reasons": reasons,
    }


def _point_in_time_signal(
    index: int,
    as_of_close_time_ms: int,
    candles_by_interval: dict[str, list[dict]],
    benchmark_by_interval: dict[str, list[dict]],
    close_times_by_interval: dict[str, list[int]],
    indicator_cache: dict,
    *,
    symbol: str | None = None,
    benchmark_symbol: str = "BTCUSDT",
) -> dict:
    """Evaluate the existing eligibility rules using only bars closed by t."""
    timeframes = {}
    atr_15m = None
    timeframe_age_ms = {}
    quality = {"status": "valid", "validation_mode": "strict_historical_contiguous"}
    for interval in REQUIRED_TIMEFRAMES:
        close_times = close_times_by_interval[interval]
        prefix_end = bisect_right(close_times, as_of_close_time_ms)
        if prefix_end < MIN_HISTORY_BARS:
            return {
                "status": "unavailable",
                "signal": "WAIT",
                "reasons": [interval + "_insufficient_history_as_of_signal_time"],
                "atr_14": None,
            }
        latest_age_ms = as_of_close_time_ms - close_times[prefix_end - 1]
        if latest_age_ms < 0 or latest_age_ms >= INTERVAL_MS[interval]:
            return {
                "status": "unavailable",
                "signal": "WAIT",
                "reasons": [interval + "_stale_as_of_signal_time"],
                "atr_14": None,
            }
        timeframe_age_ms[interval] = latest_age_ms
        cached = indicator_cache[interval].get(prefix_end)
        if cached is None:
            symbol_prefix = candles_by_interval[interval][:prefix_end]
            benchmark_prefix = benchmark_by_interval[interval][:prefix_end]
            cached = compute_futures_indicators(
                symbol_prefix,
                quality,
                btc_candles=benchmark_prefix,
                btc_quality_report=quality,
            )
            indicator_cache[interval][prefix_end] = cached
        timeframes[interval] = {
            "quality_report": quality,
            "indicators": cached,
        }
        if interval == "15m":
            atr_section = cached.get("atr_14") if isinstance(cached, dict) else None
            atr_15m = _finite(atr_section.get("value")) if isinstance(atr_section, dict) else None

    decision = evaluate_futures_research_signal(
        timeframes, symbol=symbol, benchmark_symbol=benchmark_symbol
    )
    return {
        **decision,
        "atr_14": atr_15m,
        "timeframe_age_ms": timeframe_age_ms,
        "as_of_close_time_ms": as_of_close_time_ms,
    }


def _simulate_segment(
    candles: list[dict],
    signals: list[dict],
    start_index: int,
    end_index: int,
    initial_equity: float,
    *,
    symbol: str,
    fee_bps_per_side: float,
    slippage_bps_per_side: float,
    risk_per_trade: float,
    max_leverage: float,
    stop_atr_multiple: float,
    target_r_multiple: float,
    max_hold_bars: int,
    funding_events: list[dict] | None = None,
) -> dict:
    equity = initial_equity
    funding_events = funding_events or []
    peak = equity
    max_drawdown = 0.0
    exposure_bars = 0
    trades: list[dict] = []
    equity_curve = [equity]
    fee_rate = fee_bps_per_side / 10_000.0
    slippage_rate = slippage_bps_per_side / 10_000.0
    index = max(0, start_index)
    end_index = min(end_index, len(candles))

    while index < end_index - 1 and equity > 0:
        signal = signals[index]
        side = "long" if signal.get("signal") == "BUY" else "short" if signal.get("signal") == "SELL" else None
        atr = _finite(signal.get("atr_14"))
        if signal.get("status") != "candidate" or side is None or atr is None or atr <= 0:
            index += 1
            continue

        entry_index = index + 1
        entry_bar = candles[entry_index]
        raw_entry = entry_bar["open"]
        entry_fill = raw_entry * (1 + slippage_rate if side == "long" else 1 - slippage_rate)
        risk_distance = atr * stop_atr_multiple
        if risk_distance <= 0 or entry_fill <= 0:
            index += 1
            continue
        stop_price = entry_fill - risk_distance if side == "long" else entry_fill + risk_distance
        target_price = entry_fill + risk_distance * target_r_multiple if side == "long" else entry_fill - risk_distance * target_r_multiple
        if stop_price <= 0 or target_price <= 0:
            index += 1
            continue

        risk_budget = equity * risk_per_trade
        planned_stop_fill = stop_price * (1 - slippage_rate if side == "long" else 1 + slippage_rate)
        fee_cost_per_unit_at_stop = fee_rate * (entry_fill + planned_stop_fill)
        all_in_risk_per_unit = abs(entry_fill - planned_stop_fill) + fee_cost_per_unit_at_stop
        if all_in_risk_per_unit <= 0:
            index += 1
            continue
        risk_quantity = risk_budget / all_in_risk_per_unit
        notional_cap = equity * max_leverage
        quantity = min(risk_quantity, notional_cap / entry_fill)
        if quantity <= 0:
            index += 1
            continue

        entry_notional = quantity * entry_fill
        entry_fee = entry_notional * fee_rate
        last_exit_index = min(end_index - 1, entry_index + max_hold_bars - 1)
        exit_reference = candles[last_exit_index]["close"]
        exit_reason = "segment_end_exit" if last_exit_index < entry_index + max_hold_bars - 1 else "time_exit"
        exit_index = last_exit_index

        for future_index in range(entry_index, last_exit_index + 1):
            bar = candles[future_index]
            if side == "long":
                stop_hit = bar["low"] <= stop_price
                target_hit = bar["high"] >= target_price
                if stop_hit:
                    exit_reference = min(bar["open"], stop_price) if bar["open"] < stop_price else stop_price
                    exit_reason = "stop_loss"
                    exit_index = future_index
                    break
                if target_hit:
                    exit_reference = target_price
                    exit_reason = "target"
                    exit_index = future_index
                    break
            else:
                stop_hit = bar["high"] >= stop_price
                target_hit = bar["low"] <= target_price
                if stop_hit:
                    exit_reference = max(bar["open"], stop_price) if bar["open"] > stop_price else stop_price
                    exit_reason = "stop_loss"
                    exit_index = future_index
                    break
                if target_hit:
                    exit_reference = target_price
                    exit_reason = "target"
                    exit_index = future_index
                    break
            # If stop and target both touch the same candle, the stop branch wins.

        exit_fill = exit_reference * (1 - slippage_rate if side == "long" else 1 + slippage_rate)
        exit_notional = quantity * exit_fill
        exit_fee = exit_notional * fee_rate
        gross_pnl = quantity * (exit_fill - entry_fill) if side == "long" else quantity * (entry_fill - exit_fill)
        fees = entry_fee + exit_fee
        entry_time_ms = entry_bar["open_time_ms"]
        exit_time_ms = candles[exit_index]["close_time_ms"]
        direction_sign = 1 if side == "long" else -1
        if exit_reason in ("stop_loss", "target"):
            funding_cutoff = candles[exit_index]["open_time_ms"]
            applied_funding = [
                event for event in funding_events
                if entry_time_ms < event["funding_time_ms"] < funding_cutoff
            ]
            ambiguous_funding = [
                event for event in funding_events
                if entry_time_ms < event["funding_time_ms"] <= exit_time_ms
                and event["funding_time_ms"] >= funding_cutoff
            ]
        else:
            applied_funding = [
                event for event in funding_events
                if entry_time_ms < event["funding_time_ms"] <= exit_time_ms
            ]
            ambiguous_funding = []
        funding_cashflow = sum(
            -direction_sign * quantity * event["mark_price"] * event["funding_rate"]
            for event in applied_funding
        )
        funding_paid = max(0.0, -funding_cashflow)
        funding_received = max(0.0, funding_cashflow)
        net_pnl = gross_pnl - fees + funding_cashflow
        slippage_cost = quantity * (abs(entry_fill - raw_entry) + abs(exit_fill - exit_reference))
        equity_before = equity
        equity = max(0.0, equity + net_pnl)
        peak = max(peak, equity)
        drawdown = (peak - equity) / peak * 100.0 if peak > 0 else 0.0
        max_drawdown = max(max_drawdown, drawdown)
        bars_held = exit_index - entry_index + 1
        exposure_bars += bars_held
        trades.append({
            "symbol": symbol,
            "side": side,
            "signal_index": index,
            "entry_index": entry_index,
            "exit_index": exit_index,
            "signal_time_ms": candles[index]["close_time_ms"],
            "entry_time_ms": entry_bar["open_time_ms"],
            "exit_time_ms": candles[exit_index]["close_time_ms"],
            "signal": signal["signal"],
            "signal_ruleset_version": RULESET_VERSION,
            "signal_reasons": list(signal.get("reasons", [])) if isinstance(signal.get("reasons"), list) else [],
            "signal_evidence": deepcopy(signal.get("evidence")) if isinstance(signal.get("evidence"), dict) else None,
            "timeframe_age_ms": deepcopy(signal.get("timeframe_age_ms")) if isinstance(signal.get("timeframe_age_ms"), dict) else None,
            "entry_price": round(entry_fill, 10),
            "stop_price": round(stop_price, 10),
            "target_price": round(target_price, 10),
            "exit_price": round(exit_fill, 10),
            "exit_reason": exit_reason,
            "risk_reward_target": target_r_multiple,
            "quantity": round(quantity, 10),
            "notional": round(entry_notional, 8),
            "leverage_cap": max_leverage,
            "risk_budget": round(risk_budget, 8),
            "price_risk_at_stop": round(quantity * risk_distance, 8),
            "all_in_risk_at_planned_stop": round(quantity * all_in_risk_per_unit, 8),
            "risk_at_stop": round(quantity * all_in_risk_per_unit, 8),
            "planned_stop_exit_fill": round(planned_stop_fill, 10),
            "gross_pnl_after_slippage": round(gross_pnl, 8),
            "fees_paid": round(fees, 8),
            "funding_cashflow": round(funding_cashflow, 8),
            "funding_paid": round(funding_paid, 8),
            "funding_received": round(funding_received, 8),
            "funding_events_applied": len(applied_funding),
            "funding_events_ambiguous_omitted": len(ambiguous_funding),
            "slippage_estimated": round(slippage_cost, 8),
            "net_pnl": round(net_pnl, 8),
            "return_pct": round(net_pnl / entry_notional * 100.0, 6) if entry_notional else 0.0,
            "bars_held": bars_held,
            "equity_before": round(equity_before, 8),
            "equity_after": round(equity, 8),
            "funding_cost_modelled": bool(applied_funding),
            "liquidation_modelled": False,
        })
        equity_curve.append(equity)
        index = exit_index + 1

    return {
        "initial_equity": initial_equity,
        "final_equity": equity,
        "trades": trades,
        "equity_curve": equity_curve,
        "max_drawdown_pct": max_drawdown,
        "exposure_bars": exposure_bars,
    }


def _metrics(result: dict, initial_equity: float) -> dict:
    trades = result["trades"]
    winners = [trade for trade in trades if trade["net_pnl"] > 0]
    losers = [trade for trade in trades if trade["net_pnl"] < 0]
    positive_net = sum(trade["net_pnl"] for trade in winners)
    negative_net = abs(sum(trade["net_pnl"] for trade in losers))
    final_equity = result["final_equity"]
    return {
        "trade_count": len(trades),
        "long_trade_count": sum(trade["side"] == "long" for trade in trades),
        "short_trade_count": sum(trade["side"] == "short" for trade in trades),
        "initial_equity": round(initial_equity, 8),
        "final_equity": round(final_equity, 8),
        "net_return_pct": round((final_equity / initial_equity - 1) * 100.0, 6) if initial_equity else 0.0,
        "win_rate_pct": round(len(winners) / len(trades) * 100.0, 4) if trades else None,
        "profit_factor_net": round(positive_net / negative_net, 6) if negative_net > 0 else None,
        "expectancy_net_per_trade": round(sum(trade["net_pnl"] for trade in trades) / len(trades), 8) if trades else None,
        "max_drawdown_pct": round(result["max_drawdown_pct"], 6),
        "fees_paid": round(sum(trade["fees_paid"] for trade in trades), 8),
        "slippage_estimated": round(sum(trade["slippage_estimated"] for trade in trades), 8),
        "funding_cashflow": round(sum(trade["funding_cashflow"] for trade in trades), 8),
        "funding_paid": round(sum(trade["funding_paid"] for trade in trades), 8),
        "funding_received": round(sum(trade["funding_received"] for trade in trades), 8),
        "funding_events_applied": sum(trade["funding_events_applied"] for trade in trades),
        "funding_events_ambiguous_omitted": sum(trade["funding_events_ambiguous_omitted"] for trade in trades),
        "exposure_bars": result["exposure_bars"],
        "average_holding_bars": round(sum(trade["bars_held"] for trade in trades) / len(trades), 4) if trades else None,
    }


def run_usdm_futures_backtest(
    symbol: str,
    candles_by_interval: dict[str, list[dict]],
    benchmark_candles_by_interval: dict[str, list[dict]],
    *,
    benchmark_symbol: str = "BTCUSDT",
    initial_equity: float = 10_000.0,
    fee_bps_per_side: float = 6.0,
    slippage_bps_per_side: float = 5.0,
    risk_per_trade: float = 0.01,
    max_leverage: float = 1.0,
    stop_atr_multiple: float = 1.5,
    target_r_multiple: float = 2.0,
    max_hold_bars: int = 24,
    folds: int = 3,
    funding_events: Iterable[dict] | None = None,
) -> dict:
    """Backtest the current provisional rules with next-15m-open execution.

    All supplied bars must be historical closed candles. Signals at 15m close
    t enter no earlier than the next 15m open. Stop is assumed first if stop
    and target are both touched inside one candle.
    """
    normalized_symbol = str(symbol or "").strip().upper()
    normalized_benchmark = str(benchmark_symbol or "").strip().upper()
    if not normalized_symbol or not normalized_benchmark:
        raise ValueError("symbol and benchmark_symbol are required")
    normalized_funding_events, funding_data_status = _normalize_funding_events(funding_events, normalized_symbol)
    for name, value, minimum in (
        ("initial_equity", initial_equity, 1e-9),
        ("fee_bps_per_side", fee_bps_per_side, 0.0),
        ("slippage_bps_per_side", slippage_bps_per_side, 0.0),
        ("risk_per_trade", risk_per_trade, 1e-9),
        ("max_leverage", max_leverage, 1.0),
        ("stop_atr_multiple", stop_atr_multiple, 1e-9),
        ("target_r_multiple", target_r_multiple, 1e-9),
    ):
        number = _finite(value)
        if number is None or number < minimum:
            raise ValueError(f"{name} must be finite and within its allowed range.")
    initial_equity = float(initial_equity)
    fee_bps_per_side = float(fee_bps_per_side)
    slippage_bps_per_side = float(slippage_bps_per_side)
    risk_per_trade = float(risk_per_trade)
    max_leverage = float(max_leverage)
    stop_atr_multiple = float(stop_atr_multiple)
    target_r_multiple = float(target_r_multiple)
    if risk_per_trade > 0.05:
        raise ValueError("risk_per_trade cannot exceed 5%.")
    if max_leverage > 2.0:
        raise ValueError("max_leverage cannot exceed 2x in this conservative research model.")
    if fee_bps_per_side > 1_000 or slippage_bps_per_side > 1_000:
        raise ValueError("fee and slippage assumptions cannot exceed 1,000 bps per side.")
    if stop_atr_multiple > 20 or target_r_multiple > 20:
        raise ValueError("stop and target ATR/R multiples cannot exceed 20.")
    if isinstance(max_hold_bars, bool) or not isinstance(max_hold_bars, int) or not 1 <= max_hold_bars <= 200:
        raise ValueError("max_hold_bars must be between 1 and 200.")
    if isinstance(folds, bool) or not isinstance(folds, int) or not 2 <= folds <= 5:
        raise ValueError("folds must be between 2 and 5.")

    historical: dict[str, list[dict]] = {}
    benchmark: dict[str, list[dict]] = {}
    data_quality = {
        "symbol": {},
        "benchmark": {},
        "timestamp_alignment": {},
        "funding": {
            "status": funding_data_status,
            "events_supplied": len(normalized_funding_events),
            "completeness_verified": False if normalized_funding_events else None,
        },
    }
    invalid = False
    insufficient = False
    oversized = False
    for interval in REQUIRED_TIMEFRAMES:
        symbol_rows, symbol_quality = validate_historical_candles(
            candles_by_interval.get(interval) if isinstance(candles_by_interval, dict) else None,
            interval,
        )
        benchmark_rows, benchmark_quality = validate_historical_candles(
            benchmark_candles_by_interval.get(interval) if isinstance(benchmark_candles_by_interval, dict) else None,
            interval,
        )
        historical[interval] = symbol_rows
        benchmark[interval] = benchmark_rows
        data_quality["symbol"][interval] = symbol_quality
        data_quality["benchmark"][interval] = benchmark_quality
        if symbol_quality["status"] == "invalid_data" or benchmark_quality["status"] == "invalid_data":
            invalid = True
        if symbol_quality["status"] == "insufficient_history" or benchmark_quality["status"] == "insufficient_history":
            insufficient = True
        if symbol_quality["status"] == "history_limit_exceeded" or benchmark_quality["status"] == "history_limit_exceeded":
            oversized = True
        symbol_times = [row["open_time_ms"] for row in symbol_rows]
        benchmark_times = [row["open_time_ms"] for row in benchmark_rows]
        aligned = symbol_times == benchmark_times
        data_quality["timestamp_alignment"][interval] = {
            "aligned": aligned,
            "symbol_bars": len(symbol_times),
            "benchmark_bars": len(benchmark_times),
        }
        if not aligned:
            invalid = True
            data_quality["timestamp_alignment"][interval]["reason"] = "symbol_benchmark_timestamps_must_match"

    if invalid:
        return {
            "status": "invalid_data",
            "symbol": normalized_symbol,
            "benchmark_symbol": normalized_benchmark,
            "data_quality": data_quality,
            "live_verified": False,
            "strategy_validation_status": "not_validated",
        }
    if oversized:
        return {
            "status": "history_limit_exceeded",
            "symbol": normalized_symbol,
            "benchmark_symbol": normalized_benchmark,
            "data_quality": data_quality,
            "live_verified": False,
            "strategy_validation_status": "not_validated",
        }
    if insufficient:
        return {
            "status": "insufficient_history",
            "symbol": normalized_symbol,
            "benchmark_symbol": normalized_benchmark,
            "data_quality": data_quality,
            "live_verified": False,
            "strategy_validation_status": "not_validated",
        }

    execution_candles = historical[EXECUTION_INTERVAL]
    close_times_by_interval = {
        interval: [row["close_time_ms"] for row in historical[interval]]
        for interval in REQUIRED_TIMEFRAMES
    }
    indicator_cache = {interval: {} for interval in REQUIRED_TIMEFRAMES}
    signals = []
    for index, candle in enumerate(execution_candles[:-1]):
        signals.append(_point_in_time_signal(
            index,
            candle["close_time_ms"],
            historical,
            benchmark,
            close_times_by_interval,
            indicator_cache,
            symbol=normalized_symbol,
            benchmark_symbol=normalized_benchmark,
        ))
    signals.append({"status": "unavailable", "signal": "WAIT", "reasons": ["no_next_bar_for_execution"], "atr_14": None})

    signal_counts = {
        "observations": len(signals),
        "buy_candidates": sum(row.get("status") == "candidate" and row.get("signal") == "BUY" for row in signals),
        "sell_candidates": sum(row.get("status") == "candidate" and row.get("signal") == "SELL" for row in signals),
        "wait": sum(row.get("status") == "wait" for row in signals),
        "unavailable": sum(row.get("status") == "unavailable" for row in signals),
    }

    train_end = max(1, int(len(execution_candles) * 0.5))
    train_result = _simulate_segment(
        execution_candles, signals, 0, train_end, initial_equity,
        symbol=normalized_symbol, fee_bps_per_side=fee_bps_per_side,
        slippage_bps_per_side=slippage_bps_per_side, risk_per_trade=risk_per_trade,
        max_leverage=max_leverage, stop_atr_multiple=stop_atr_multiple,
        target_r_multiple=target_r_multiple, max_hold_bars=max_hold_bars,
        funding_events=normalized_funding_events,
    )
    test_start = train_end
    # Simulate the entire OOS window continuously. Periods below are reporting
    # slices by signal time, not separate simulations; open trades are never
    # force-closed merely because a reporting period ended.
    test_result = _simulate_segment(
        execution_candles, signals, test_start, len(execution_candles), initial_equity,
        symbol=normalized_symbol, fee_bps_per_side=fee_bps_per_side,
        slippage_bps_per_side=slippage_bps_per_side, risk_per_trade=risk_per_trade,
        max_leverage=max_leverage, stop_atr_multiple=stop_atr_multiple,
        target_r_multiple=target_r_multiple, max_hold_bars=max_hold_bars,
        funding_events=normalized_funding_events,
    )
    in_sample_metrics = _metrics(train_result, initial_equity)
    out_of_sample_metrics = _metrics(test_result, initial_equity)

    test_length = max(1, (len(execution_candles) - test_start) // folds)
    period_boundaries = []
    for period_index in range(folds):
        period_start = test_start + period_index * test_length
        period_end = len(execution_candles) if period_index == folds - 1 else min(
            len(execution_candles), period_start + test_length
        )
        if period_start >= period_end:
            continue
        period_boundaries.append((period_index + 1, period_start, period_end))

    period_summaries = []
    period_by_signal = {}
    for period_number, period_start, period_end in period_boundaries:
        period_signals = signals[period_start:period_end]
        period_trades = [
            trade for trade in test_result["trades"]
            if period_start <= trade["signal_index"] < period_end
        ]
        winners = [trade for trade in period_trades if trade["net_pnl"] > 0]
        losers = [trade for trade in period_trades if trade["net_pnl"] < 0]
        gross_profit = sum(trade["net_pnl"] for trade in winners)
        gross_loss = abs(sum(trade["net_pnl"] for trade in losers))
        period_summaries.append({
            "period": period_number,
            "start_index": period_start,
            "end_index_exclusive": period_end,
            "signal_observations": len(period_signals),
            "buy_candidates": sum(
                row.get("status") == "candidate" and row.get("signal") == "BUY"
                for row in period_signals
            ),
            "sell_candidates": sum(
                row.get("status") == "candidate" and row.get("signal") == "SELL"
                for row in period_signals
            ),
            "trade_count": len(period_trades),
            "long_trade_count": sum(trade["side"] == "long" for trade in period_trades),
            "short_trade_count": sum(trade["side"] == "short" for trade in period_trades),
            "win_rate_pct": round(len(winners) / len(period_trades) * 100.0, 4) if period_trades else None,
            "profit_factor_net": round(gross_profit / gross_loss, 6) if gross_loss > 0 else None,
            "net_pnl": round(sum(trade["net_pnl"] for trade in period_trades), 8),
            "fees_paid": round(sum(trade["fees_paid"] for trade in period_trades), 8),
            "funding_cashflow": round(sum(trade["funding_cashflow"] for trade in period_trades), 8),
            "slippage_estimated": round(sum(trade["slippage_estimated"] for trade in period_trades), 8),
            "reporting_basis": "trade_attributed_to_signal_index; execution_may_continue_into_later_period",
        })
        for trade in period_trades:
            period_by_signal[trade["signal_index"]] = period_number

    out_of_sample_metrics["period_count"] = len(period_summaries)
    out_of_sample_metrics["minimum_trades_for_review"] = 30

    all_trades = []
    for trade in train_result["trades"]:
        all_trades.append({**trade, "segment": "in_sample"})
    for trade in test_result["trades"]:
        all_trades.append({
            **trade,
            "segment": "out_of_sample",
            "period": period_by_signal.get(trade["signal_index"]),
        })

    return {
        "schema_version": "1.0",
        "status": "completed",
        "symbol": normalized_symbol,
        "benchmark_symbol": normalized_benchmark,
        "methodology": "point_in_time_multi_timeframe_fixed_rules_train_oos",
        "strategy_ruleset_version": RULESET_VERSION,
        "execution_model_version": EXECUTION_MODEL_VERSION,
        "data_provenance": "caller_supplied_historical_candles",
        "data_quality": data_quality,
        "signal_observations": signal_counts,
        "execution_assumptions": {
            "decision_time": "15m candle close",
            "entry_time": "next 15m candle open",
            "side_support": ["long", "short"],
            "fee_type": "taker",
            "fee_bps_per_side": fee_bps_per_side,
            "slippage_bps_per_side": slippage_bps_per_side,
            "risk_per_trade": risk_per_trade,
            "max_leverage": max_leverage,
            "stop_atr_multiple": stop_atr_multiple,
            "target_r_multiple": target_r_multiple,
            "max_hold_bars": max_hold_bars,
            "same_bar_stop_target_order": "stop_first",
            "funding_costs_modelled": bool(normalized_funding_events),
            "funding_data_status": funding_data_status,
            "position_sizing_risk_basis": "planned_stop_price_including_exit_slippage_and_entry_exit_fees; stop-gap loss can exceed budget",
            "liquidation_modelled": False,
        },
        "in_sample": in_sample_metrics,
        "out_of_sample": out_of_sample_metrics,
        "out_of_sample_periods": period_summaries,
        "out_of_sample_period_policy": "one_continuous_OOS_simulation; period reports attribute trades by signal_index and do not close positions at reporting boundaries",
        "trades": all_trades,
        "funding": {
            "status": funding_data_status,
            "events_supplied": len(normalized_funding_events),
            "cashflow_total": round(sum(trade["funding_cashflow"] for trade in all_trades), 8),
            "events_applied": sum(trade["funding_events_applied"] for trade in all_trades),
            "ambiguous_events_omitted": sum(trade["funding_events_ambiguous_omitted"] for trade in all_trades),
            "completeness_verified": False if normalized_funding_events else None,
        },
        "strategy_validation_status": (
            "insufficient_out_of_sample_trades"
            if out_of_sample_metrics["trade_count"] < 30
            else "requires_independent_review"
        ),
        "performance_claim_allowed": False,
        "live_verified": False,
        "trading_enabled": False,
        "orders_created": False,
        "limitations": [
            "This is an experimental execution model for provisional eligibility rules, not a validated profitable strategy.",
            "Provided funding events are applied to held positions, but event-stream completeness and provenance are not verified.",
            "Liquidation, maintenance margin, insurance fund, partial fills, market impact and exchange outages are not modeled.",
            "Historical universe survivorship and delisting bias are not controlled by this single-symbol input.",
            "Historical data source rights and completeness must be established separately.",
            "Intrabar ordering is unknowable from OHLC candles; stop-loss is conservatively assumed first if stop and target both touch.",
            "Fees and slippage are assumptions; actual account tier, maker/taker mix and execution quality may differ.",
            "Drawdown is measured at trade-close equity points, not intrabar mark-to-market equity.",
            "If funding events are not supplied, perpetual-futures results omit funding and are incomplete; supplied event completeness remains unverified.",
            "Out-of-sample reporting periods are attribution slices within one continuous simulation; trades may close in a later reporting period.",
            "Position sizing includes planned stop slippage and entry/exit fees, but an adverse stop gap may still exceed the risk budget.",
            "No parameter optimization or walk-forward refitting is performed; all rules and execution parameters are fixed for this run.",
        ],
    }
