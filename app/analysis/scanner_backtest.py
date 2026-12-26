"""Deterministic, no-lookahead walk-forward baseline for Binance Spot candles.

This is an experimental long-only research backtest. It does not execute orders,
claim profitability, or control survivorship bias without historical universe data.
"""
from __future__ import annotations

from math import isfinite
from typing import Any, Iterable

INTERVAL_MS = {
    "15m": 15 * 60 * 1000,
    "1h": 60 * 60 * 1000,
    "4h": 4 * 60 * 60 * 1000,
    "1d": 24 * 60 * 60 * 1000,
}
WEIGHTS = {
    "higher_timeframe_trend": 20,
    "momentum": 15,
    "btc_relative_strength": 20,
    "volume_confirmation": 15,
    "market_structure": 15,
    "volatility_quality": 10,
    "data_quality": 5,
}


def _timestamp_ms(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)) and isfinite(float(value)):
        return int(value)
    if not isinstance(value, str) or not value.strip():
        return None
    from datetime import datetime
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.utcoffset() is None:
        return None
    return int(parsed.timestamp() * 1000)


def _finite(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if isfinite(number) else None


def _normalize_candles(rows: Iterable[dict], interval: str) -> tuple[list[dict], list[str]]:
    step = INTERVAL_MS[interval]
    candles: list[dict] = []
    errors: list[str] = []
    raw_rows = list(rows or [])
    for index, row in enumerate(raw_rows):
        if not isinstance(row, dict):
            errors.append(f"row_{index}_not_an_object")
            continue
        if row.get("is_closed") is not True:
            if index == len(raw_rows) - 1:
                continue
            errors.append(f"row_{index}_is_incomplete")
            continue
        open_ms = _timestamp_ms(row.get("open_time"))
        close_ms = _timestamp_ms(row.get("close_time"))
        values = {key: _finite(row.get(key)) for key in ("open", "high", "low", "close", "volume", "quote_volume")}
        if open_ms is None or close_ms is None:
            errors.append(f"row_{index}_has_invalid_timestamp")
            continue
        if any(value is None for value in values.values()):
            errors.append(f"row_{index}_has_non_finite_ohlcv")
            continue
        o, h, low, close = (values[key] for key in ("open", "high", "low", "close"))
        if min(o, h, low, close) <= 0 or values["volume"] < 0 or values["quote_volume"] < 0:
            errors.append(f"row_{index}_has_invalid_price_or_volume")
            continue
        if h < max(o, close, low) or low > min(o, close, h) or close_ms < open_ms:
            errors.append(f"row_{index}_has_invalid_ohlc_relationship")
            continue
        if close_ms - open_ms != step - 1:
            errors.append(f"row_{index}_has_interval_mismatch")
            continue
        candles.append({
            "open_time_ms": open_ms,
            "close_time_ms": close_ms,
            **values,
        })
    for index in range(1, len(candles)):
        if candles[index]["open_time_ms"] <= candles[index - 1]["open_time_ms"]:
            errors.append("duplicate_or_out_of_order_candle_open_time")
            break
    if not errors:
        for index in range(1, len(candles)):
            if candles[index]["open_time_ms"] - candles[index - 1]["open_time_ms"] != step:
                errors.append("missing_or_misaligned_candle_interval")
                break
    return candles, errors


def _ema(values: list[float], period: int) -> list[float | None]:
    result: list[float | None] = [None] * len(values)
    if len(values) < period:
        return result
    current = sum(values[:period]) / period
    result[period - 1] = current
    alpha = 2 / (period + 1)
    for index in range(period, len(values)):
        current = values[index] * alpha + current * (1 - alpha)
        result[index] = current
    return result


def _rsi(values: list[float], period: int = 14) -> list[float | None]:
    result: list[float | None] = [None] * len(values)
    if len(values) <= period:
        return result
    changes = [values[index] - values[index - 1] for index in range(1, len(values))]
    average_gain = sum(max(change, 0.0) for change in changes[:period]) / period
    average_loss = sum(max(-change, 0.0) for change in changes[:period]) / period
    result[period] = 100.0 if average_loss == 0 else 100 - (100 / (1 + average_gain / average_loss))
    for index in range(period + 1, len(values)):
        change = changes[index - 1]
        average_gain = (average_gain * (period - 1) + max(change, 0.0)) / period
        average_loss = (average_loss * (period - 1) + max(-change, 0.0)) / period
        result[index] = 100.0 if average_loss == 0 else 100 - (100 / (1 + average_gain / average_loss))
    return result


def _atr(candles: list[dict], period: int = 14) -> list[float | None]:
    result: list[float | None] = [None] * len(candles)
    true_ranges: list[float] = []
    for index, candle in enumerate(candles):
        previous_close = candles[index - 1]["close"] if index else candle["close"]
        true_ranges.append(max(
            candle["high"] - candle["low"],
            abs(candle["high"] - previous_close),
            abs(candle["low"] - previous_close),
        ))
    if len(true_ranges) < period:
        return result
    current = sum(true_ranges[:period]) / period
    result[period - 1] = current
    for index in range(period, len(true_ranges)):
        current = (current * (period - 1) + true_ranges[index]) / period
        result[index] = current
    return result


def _indicators(candles: list[dict]) -> dict:
    closes = [row["close"] for row in candles]
    ema20, ema50, ema200 = _ema(closes, 20), _ema(closes, 50), _ema(closes, 200)
    rsi = _rsi(closes)
    atr = _atr(candles)
    macd_fast, macd_slow = _ema(closes, 12), _ema(closes, 26)
    macd = [
        (fast - slow) if fast is not None and slow is not None else None
        for fast, slow in zip(macd_fast, macd_slow)
    ]
    valid_macd = [value for value in macd if value is not None]
    signal_values = _ema(valid_macd, 9)
    signal_by_index: dict[int, float] = {}
    valid_index = 0
    for index, value in enumerate(macd):
        if value is not None:
            if signal_values[valid_index] is not None:
                signal_by_index[index] = signal_values[valid_index]
            valid_index += 1
    histogram = [
        value - signal_by_index[index] if value is not None and index in signal_by_index else None
        for index, value in enumerate(macd)
    ]
    return {"ema20": ema20, "ema50": ema50, "ema200": ema200, "rsi": rsi, "atr": atr, "macd_histogram": histogram}


def _relative_strength(candles: list[dict], benchmark_by_close: dict[int, dict], index: int, period: int = 20) -> float | None:
    if index < period:
        return None
    current = candles[index]
    previous = candles[index - period]
    current_btc = benchmark_by_close.get(current["close_time_ms"])
    previous_btc = benchmark_by_close.get(previous["close_time_ms"])
    if current_btc is None:
        return None
    previous_btc = benchmark_by_close.get(previous["close_time_ms"])
    if previous_btc is None or previous_btc["close"] <= 0:
        return None
    coin_return = current["close"] / previous["close"] - 1
    btc_return = current_btc["close"] / previous_btc["close"] - 1
    return (coin_return - btc_return) * 100


def _signal(candles: list[dict], indicators: dict, benchmark_by_close: dict[int, dict], index: int) -> dict | None:
    if index < 200:
        return None
    ema20, ema50, ema200 = (indicators[key][index] for key in ("ema20", "ema50", "ema200"))
    rsi, atr = indicators["rsi"][index], indicators["atr"][index]
    histogram = indicators["macd_histogram"][index]
    previous_histogram = indicators["macd_histogram"][index - 1]
    if any(value is None for value in (ema20, ema50, ema200, rsi, atr, histogram, previous_histogram)) or atr <= 0:
        return None
    relative_strength = _relative_strength(candles, benchmark_by_close, index)
    if relative_strength is None:
        return None
    prior_volumes = [row["quote_volume"] for row in candles[index - 20:index]]
    average_volume = sum(prior_volumes) / len(prior_volumes) if prior_volumes else 0
    relative_volume = candles[index]["quote_volume"] / average_volume if average_volume > 0 else 0
    prior_high = max(row["high"] for row in candles[index - 20:index])
    breakout = candles[index]["close"] > prior_high
    atr_pct = atr / candles[index]["close"] * 100
    trend = ema20 > ema50 > ema200
    momentum = 50 <= rsi <= 70 and histogram > 0 and histogram >= previous_histogram
    rs = relative_strength > 0
    volume = relative_volume >= 1.2
    volatility = 0.2 <= atr_pct <= 8.0
    score = (
        (WEIGHTS["higher_timeframe_trend"] if trend else 0)
        + (WEIGHTS["momentum"] if momentum else 0)
        + (WEIGHTS["btc_relative_strength"] if rs else 0)
        + (WEIGHTS["volume_confirmation"] if volume else 0)
        + (WEIGHTS["market_structure"] if breakout else 0)
        + (WEIGHTS["volatility_quality"] if volatility else 0)
        + WEIGHTS["data_quality"]
    )
    if score < 70 or not all((trend, momentum, rs, volume, breakout, volatility)):
        return None
    return {
        "score": score,
        "atr": atr,
        "relative_strength_pct": relative_strength,
        "relative_volume": relative_volume,
        "rsi": rsi,
    }


def _simulate_segment(
    candles: list[dict],
    indicators: dict,
    benchmark_by_close: dict[int, dict],
    start_index: int,
    end_index: int,
    initial_equity: float,
    *,
    fee_bps: float,
    slippage_bps: float,
    risk_per_trade: float,
    stop_atr_multiple: float,
    target_r_multiple: float,
    max_hold_bars: int,
) -> dict:
    equity = initial_equity
    peak = equity
    max_drawdown = 0.0
    trades: list[dict] = []
    equity_curve = [equity]
    fee_rate, slippage_rate = fee_bps / 10_000, slippage_bps / 10_000
    index = max(start_index, 200)
    end_index = min(end_index, len(candles))
    while index < end_index - 1:
        signal = _signal(candles, indicators, benchmark_by_close, index)
        if signal is None:
            index += 1
            continue
        entry_index = index + 1
        entry_bar = candles[entry_index]
        entry_price = entry_bar["open"] * (1 + slippage_rate)
        stop_price = entry_price - signal["atr"] * stop_atr_multiple
        risk_per_unit = entry_price - stop_price
        if risk_per_unit <= 0 or entry_price <= 0:
            index += 1
            continue
        risk_budget = equity * risk_per_trade
        quantity = min(risk_budget / risk_per_unit, equity / entry_price)
        if quantity <= 0:
            index += 1
            continue
        entry_notional = quantity * entry_price
        entry_fee = entry_notional * fee_rate
        target_price = entry_price + risk_per_unit * target_r_multiple
        last_exit_index = min(end_index - 1, entry_index + max_hold_bars - 1)
        exit_price = candles[last_exit_index]["close"]
        exit_reason = "time_exit"
        exit_index = last_exit_index
        stop_gap_fill = False
        for future_index in range(entry_index, last_exit_index + 1):
            future = candles[future_index]
            stop_hit = future["low"] <= stop_price
            target_hit = future["high"] >= target_price
            if stop_hit:
                stop_gap_fill = future["open"] < stop_price
                exit_price = min(future["open"], stop_price)
                exit_reason = "stop_loss"
                exit_index = future_index
                break
            if target_hit:
                exit_price = target_price
                exit_reason = "target"
                exit_index = future_index
                break
        exit_fill = exit_price * (1 - slippage_rate)
        slippage_cost = quantity * (entry_bar["open"] * slippage_rate + exit_price * slippage_rate)
        exit_notional = quantity * exit_fill
        exit_fee = exit_notional * fee_rate
        gross_pnl = quantity * (exit_fill - entry_price)
        fees = entry_fee + exit_fee
        net_pnl = gross_pnl - fees
        equity_before = equity
        equity = max(0.0, equity + net_pnl)
        peak = max(peak, equity)
        drawdown = ((peak - equity) / peak * 100) if peak > 0 else 0.0
        max_drawdown = max(max_drawdown, drawdown)
        trades.append({
            "signal_index": index,
            "entry_index": entry_index,
            "exit_index": exit_index,
            "signal_score": signal["score"],
            "relative_strength_pct": round(signal["relative_strength_pct"], 4),
            "relative_volume": round(signal["relative_volume"], 4),
            "rsi": round(signal["rsi"], 4),
            "entry_price": round(entry_price, 10),
            "stop_price": round(stop_price, 10),
            "stop_gap_fill": stop_gap_fill,
            "target_price": round(target_price, 10),
            "exit_price": round(exit_fill, 10),
            "exit_reason": exit_reason,
            "risk_reward_target": target_r_multiple,
            "quantity": round(quantity, 10),
            "gross_pnl": round(gross_pnl, 8),
            "fees_paid": round(fees, 8),
            "slippage_estimated": round(slippage_cost, 8),
            "net_pnl": round(net_pnl, 8),
            "return_pct": round(net_pnl / entry_notional * 100, 6) if entry_notional else 0.0,
            "equity_before": round(equity_before, 8),
            "equity_after": round(equity, 8),
        })
        equity_curve.append(equity)
        index = exit_index + 1
    return {
        "initial_equity": initial_equity,
        "final_equity": equity,
        "trades": trades,
        "equity_curve": equity_curve,
        "max_drawdown_pct": max_drawdown,
    }


def _metrics(result: dict, initial_equity: float) -> dict:
    trades = result["trades"]
    wins = [row for row in trades if row["net_pnl"] > 0]
    losses = [row for row in trades if row["net_pnl"] < 0]
    gross_profit = sum(row["net_pnl"] for row in wins)
    gross_loss = abs(sum(row["net_pnl"] for row in losses))
    final_equity = result["final_equity"]
    return {
        "trade_count": len(trades),
        "initial_equity": round(initial_equity, 8),
        "final_equity": round(final_equity, 8),
        "net_return_pct": round((final_equity / initial_equity - 1) * 100, 6) if initial_equity else 0.0,
        "win_rate_pct": round(len(wins) / len(trades) * 100, 4) if trades else None,
        "profit_factor": round(gross_profit / gross_loss, 6) if gross_loss > 0 else None,
        "average_return_pct": round(sum(row["return_pct"] for row in trades) / len(trades), 6) if trades else None,
        "max_drawdown_pct": round(result["max_drawdown_pct"], 6),
        "fees_paid": round(sum(row["fees_paid"] for row in trades), 8),
        "slippage_estimated": round(sum(row["slippage_estimated"] for row in trades), 8),
        "gross_profit": round(gross_profit, 8),
        "gross_loss": round(gross_loss, 8),
    }


def run_walk_forward_backtest(
    candles: Iterable[dict],
    benchmark_candles: Iterable[dict],
    *,
    symbol: str,
    interval: str = "1h",
    initial_equity: float = 10_000.0,
    fee_bps: float = 10.0,
    slippage_bps: float = 5.0,
    risk_per_trade: float = 0.01,
    stop_atr_multiple: float = 1.5,
    target_r_multiple: float = 2.0,
    max_hold_bars: int = 24,
    folds: int = 3,
) -> dict:
    """Run a fixed-rule, expanding-window long-only Spot backtest.

    Signal decisions use data available through bar t; entries occur no earlier
    than bar t+1. If stop and target are both touched in one bar, stop is assumed
    first. Each fold is strictly chronological and has no overlapping positions.
    """
    normalized_symbol = str(symbol or "").strip().upper()
    if interval not in INTERVAL_MS:
        raise ValueError("Unsupported backtest interval.")
    if not normalized_symbol:
        raise ValueError("A symbol is required.")
    for name, value, minimum in (
        ("initial_equity", initial_equity, 1e-9),
        ("fee_bps", fee_bps, 0.0),
        ("slippage_bps", slippage_bps, 0.0),
        ("risk_per_trade", risk_per_trade, 1e-9),
        ("stop_atr_multiple", stop_atr_multiple, 1e-9),
        ("target_r_multiple", target_r_multiple, 1e-9),
    ):
        number = _finite(value)
        if number is None or number < minimum:
            raise ValueError(f"{name} must be finite and within its allowed range.")
    if risk_per_trade > 0.05:
        raise ValueError("risk_per_trade cannot exceed 5%.")
    if isinstance(max_hold_bars, bool) or not isinstance(max_hold_bars, int) or not 1 <= max_hold_bars <= 200:
        raise ValueError("max_hold_bars must be between 1 and 200.")
    if isinstance(folds, bool) or not isinstance(folds, int) or not 2 <= folds <= 5:
        raise ValueError("folds must be between 2 and 5.")

    normalized, errors = _normalize_candles(candles, interval)
    benchmark, benchmark_errors = _normalize_candles(benchmark_candles, interval)
    if errors or benchmark_errors:
        return {
            "status": "invalid_data",
            "symbol": normalized_symbol,
            "interval": interval,
            "data_quality": {"errors": errors + [f"benchmark:{item}" for item in benchmark_errors]},
        }
    if len(normalized) < 250 or len(benchmark) < 250:
        return {
            "status": "insufficient_history",
            "symbol": normalized_symbol,
            "interval": interval,
            "data_quality": {
                "symbol_completed_candles": len(normalized),
                "benchmark_completed_candles": len(benchmark),
                "required_completed_candles": 250,
            },
        }

    benchmark_by_close = {row["close_time_ms"]: row for row in benchmark}
    aligned = [row["close_time_ms"] for row in normalized if row["close_time_ms"] in benchmark_by_close]
    if len(aligned) < int(len(normalized) * 0.95):
        return {
            "status": "invalid_data",
            "symbol": normalized_symbol,
            "interval": interval,
            "data_quality": {
                "aligned_close_timestamps": len(aligned),
                "symbol_candles": len(normalized),
                "minimum_alignment_pct": 95.0,
            },
        }

    indicators = _indicators(normalized)
    train_end = max(220, int(len(normalized) * 0.5))
    train_result = _simulate_segment(
        normalized, indicators, benchmark_by_close, 200, train_end, initial_equity,
        fee_bps=fee_bps, slippage_bps=slippage_bps, risk_per_trade=risk_per_trade,
        stop_atr_multiple=stop_atr_multiple, target_r_multiple=target_r_multiple,
        max_hold_bars=max_hold_bars,
    )
    test_start = train_end
    test_length = max(1, (len(normalized) - test_start) // folds)
    test_results = []
    equity = initial_equity
    for fold_index in range(folds):
        fold_start = test_start + fold_index * test_length
        fold_end = len(normalized) if fold_index == folds - 1 else min(len(normalized), fold_start + test_length)
        if fold_start >= fold_end:
            continue
        result = _simulate_segment(
            normalized, indicators, benchmark_by_close, fold_start, fold_end, equity,
            fee_bps=fee_bps, slippage_bps=slippage_bps, risk_per_trade=risk_per_trade,
            stop_atr_multiple=stop_atr_multiple, target_r_multiple=target_r_multiple,
            max_hold_bars=max_hold_bars,
        )
        test_results.append(result)
        equity = result["final_equity"]

    combined_curve = [initial_equity] + [value for result in test_results for value in result["equity_curve"][1:]]
    peak_equity = initial_equity
    combined_drawdown = 0.0
    for value in combined_curve:
        peak_equity = max(peak_equity, value)
        if peak_equity > 0:
            combined_drawdown = max(combined_drawdown, (peak_equity - value) / peak_equity * 100)
    combined_test = {
        "initial_equity": initial_equity,
        "final_equity": equity,
        "trades": [trade for result in test_results for trade in result["trades"]],
        "equity_curve": combined_curve,
        "max_drawdown_pct": combined_drawdown,
    }
    return {
        "status": "completed",
        "symbol": normalized_symbol,
        "interval": interval,
        "methodology": "fixed_rule_expanding_window_walk_forward",
        "strategy": {
            "type": "long_only_spot_breakout_baseline",
            "entry": "score >= 70 and all trend, momentum, BTC-relative-strength, relative-volume, breakout and volatility gates pass",
            "exit": "1.5 ATR stop, 2R target, or 24-bar time exit",
            "weights": dict(WEIGHTS),
            "parameters": {
                "initial_equity": initial_equity,
                "risk_per_trade": risk_per_trade,
                "fee_bps_per_side": fee_bps,
                "slippage_bps_per_side": slippage_bps,
                "stop_atr_multiple": stop_atr_multiple,
                "target_r_multiple": target_r_multiple,
                "max_hold_bars": max_hold_bars,
                "folds": folds,
            },
        },
        "data_quality": {
            "symbol_completed_candles": len(normalized),
            "benchmark_completed_candles": len(benchmark),
            "aligned_close_timestamps": len(aligned),
            "alignment_pct": round(len(aligned) / len(normalized) * 100, 4),
            "incomplete_current_candle_excluded": True,
        },
        "in_sample": _metrics(train_result, initial_equity),
        "out_of_sample": _metrics(combined_test, initial_equity),
        "walk_forward_folds": [
            {
                "fold": index + 1,
                "start_index": test_start + index * test_length,
                "end_index": len(normalized) if index == folds - 1 else min(len(normalized), test_start + (index + 1) * test_length),
                **_metrics(result, result["initial_equity"]),
            }
            for index, result in enumerate(test_results)
        ],
        "trades": train_result["trades"] + combined_test["trades"],
        "limitations": [
            "This is a deterministic long-only Spot baseline, not a validated profit strategy or probability forecast.",
            "Historical universe snapshots are not supplied, so survivorship bias is not controlled.",
            "Funding, borrow costs, taxes, exchange outages and partial fills are not modeled.",
            "If stop and target are both touched in one candle, stop-loss execution is assumed first.",
            "Walk-forward folds use fixed rules; no parameter optimization or data snooping is performed.",
        ],
    }
