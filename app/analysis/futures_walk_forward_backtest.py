"""Point-in-time, fee-aware walk-forward backtest for USD-M Futures candidates.

Consumes historical closed 15m execution candles with timestamped 15m/1h/4h
quality+indicator snapshots. It uses the production research eligibility rules,
never places orders, and makes no profitability claim.
"""
from __future__ import annotations

import math
from typing import Any, Iterable

from app.analysis.futures_signal_eligibility import evaluate_futures_research_signal

INTERVAL_MS = 15 * 60 * 1000
HTF_MAX_AGE_MS = {"15m": INTERVAL_MS, "1h": 60 * 60 * 1000, "4h": 4 * 60 * 60 * 1000}


def _finite(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def _normalize_funding_events(events: Iterable[dict] | None, symbol: str) -> tuple[list[dict], str]:
    if events is None:
        return [], "not_supplied"
    normalized = []
    previous_time = None
    for index, event in enumerate(list(events)):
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


def _metrics(trades: list[dict], initial_equity: float, final_equity: float,
             max_drawdown_pct: float) -> dict:
    wins = [trade for trade in trades if trade["net_pnl"] > 0]
    losses = [trade for trade in trades if trade["net_pnl"] < 0]
    gross_profit = sum(trade["net_pnl"] for trade in wins)
    gross_loss = abs(sum(trade["net_pnl"] for trade in losses))
    return {
        "trade_count": len(trades),
        "win_rate_pct": round(len(wins) / len(trades) * 100, 4) if trades else None,
        "net_return_pct": round((final_equity / initial_equity - 1) * 100, 6) if initial_equity else 0.0,
        "profit_factor": round(gross_profit / gross_loss, 6) if gross_loss else None,
        "expectancy_per_trade": round(sum(t["net_pnl"] for t in trades) / len(trades), 8) if trades else None,
        "max_drawdown_pct": round(max_drawdown_pct, 6),
        "max_drawdown_basis": "closed_trade_equity_only; intra_trade_unrealized_drawdown_not_included",
        "fees_paid": round(sum(t["fees_paid"] for t in trades), 8),
        "slippage_estimated": round(sum(t["slippage_estimated"] for t in trades), 8),
        "funding_cashflow": round(sum(t["funding_cashflow"] for t in trades), 8),
        "funding_paid": round(sum(t["funding_paid"] for t in trades), 8),
        "funding_received": round(sum(t["funding_received"] for t in trades), 8),
        "funding_events_ambiguous_omitted": sum(t["funding_events_ambiguous_omitted"] for t in trades),
        "gross_profit": round(gross_profit, 8),
        "gross_loss": round(gross_loss, 8),
        "initial_equity": round(initial_equity, 8),
        "final_equity": round(final_equity, 8),
    }


def _validate_candles(candles: list[dict]) -> list[str]:
    errors = []
    previous_open = None
    if not isinstance(candles, list):
        return ["candles_must_be_list"]
    for index, candle in enumerate(candles):
        if not isinstance(candle, dict):
            errors.append(f"candle_{index}_not_object")
            continue
        opened = candle.get("open_time_ms")
        closed = candle.get("close_time_ms")
        raw_values = [candle.get(key) for key in ("open", "high", "low", "close")]
        if any(isinstance(value, bool) or not isinstance(value, (int, float)) for value in raw_values):
            errors.append(f"candle_{index}_ohlc_must_be_numeric")
            continue
        values = [_finite(value) for value in raw_values]
        if (isinstance(opened, bool) or not isinstance(opened, int)
                or isinstance(closed, bool) or not isinstance(closed, int)
                or any(value is None or value <= 0 for value in values)):
            errors.append(f"candle_{index}_invalid_timestamp_or_ohlc")
            continue
        op, high, low, close = values
        if (candle.get("is_closed") is not True or closed != opened + INTERVAL_MS - 1
                or opened % INTERVAL_MS or high < max(op, close, low)
                or low > min(op, close, high)):
            errors.append(f"candle_{index}_not_a_valid_closed_15m_candle")
        if previous_open is not None and opened - previous_open != INTERVAL_MS:
            errors.append(f"candle_{index}_duplicate_out_of_order_or_gap")
        previous_open = opened
    return errors


def _wilder_atr_series(candles: list[dict], period: int = 14) -> list[float | None]:
    """Compute ATR causally; value at index i uses only OHLC rows through i."""
    values: list[float | None] = [None] * len(candles)
    if period < 1 or len(candles) < period:
        return values

    true_ranges = []
    previous_close = None
    for candle in candles:
        high = _finite(candle.get("high"))
        low = _finite(candle.get("low"))
        close = _finite(candle.get("close"))
        if high is None or low is None or close is None:
            return values
        true_range = high - low if previous_close is None else max(
            high - low,
            abs(high - previous_close),
            abs(low - previous_close),
        )
        true_ranges.append(true_range)
        previous_close = close

    current = sum(true_ranges[:period]) / period
    values[period - 1] = current
    for index in range(period, len(true_ranges)):
        current = (current * (period - 1) + true_ranges[index]) / period
        values[index] = current
    return values


def _point_in_time_signal(candle: dict) -> dict:
    decision_time = candle["close_time_ms"]
    timeframes = candle.get("timeframes")
    if not isinstance(timeframes, dict):
        return {"signal": "WAIT", "status": "unavailable", "reasons": ["timeframe_snapshot_missing"]}
    for timeframe in ("15m", "1h", "4h"):
        block = timeframes.get(timeframe)
        if not isinstance(block, dict):
            return {"signal": "WAIT", "status": "unavailable", "reasons": [f"{timeframe}_snapshot_missing"]}
        close_time = block.get("close_time_ms")
        if isinstance(close_time, bool) or not isinstance(close_time, int):
            return {"signal": "WAIT", "status": "unavailable", "reasons": [f"{timeframe}_close_timestamp_missing"]}
        if close_time > decision_time:
            return {"signal": "WAIT", "status": "unavailable", "reasons": [f"{timeframe}_lookahead_detected"]}
        age = decision_time - close_time
        if (close_time + 1) % HTF_MAX_AGE_MS[timeframe] != 0:
            return {"signal": "WAIT", "status": "unavailable", "reasons": [f"{timeframe}_snapshot_interval_misaligned"]}
        if timeframe == "15m" and age != 0:
            return {"signal": "WAIT", "status": "unavailable", "reasons": ["15m_snapshot_not_current"]}
        if age < 0 or age >= HTF_MAX_AGE_MS[timeframe]:
            return {"signal": "WAIT", "status": "unavailable", "reasons": [f"{timeframe}_snapshot_stale"]}
    return evaluate_futures_research_signal(timeframes)


def _simulate(candles: list[dict], start: int, end: int, initial_equity: float,
              fee_bps: float, slippage_bps: float, risk_per_trade: float,
              stop_atr_multiple: float, target_r_multiple: float,
              max_hold_bars: int, funding_events: list[dict],
              atr_values: list[float | None]) -> dict:
    equity = initial_equity
    peak = equity
    max_drawdown = 0.0
    trades = []
    index = start
    end = min(end, len(candles))
    fee_rate = fee_bps / 10_000
    slip_rate = slippage_bps / 10_000

    while index < end - 1:
        candle = candles[index]
        signal = _point_in_time_signal(candle)
        direction = signal.get("signal")
        if direction not in ("BUY", "SELL") or signal.get("signal_eligible") is not True:
            index += 1
            continue

        entry_index = index + 1
        entry_bar = candles[entry_index]
        atr = atr_values[index] if index < len(atr_values) else None
        if atr is None or atr <= 0:
            index += 1
            continue
        raw_entry = entry_bar["open"]
        entry_price = raw_entry * (1 + slip_rate if direction == "BUY" else 1 - slip_rate)
        stop_distance = atr * stop_atr_multiple
        if direction == "BUY":
            stop_price = entry_price - stop_distance
            target_price = entry_price + stop_distance * target_r_multiple
        else:
            stop_price = entry_price + stop_distance
            target_price = entry_price - stop_distance * target_r_multiple
        if stop_price <= 0 or target_price <= 0:
            index += 1
            continue

        risk_budget = equity * risk_per_trade
        quantity = min(risk_budget / stop_distance, equity / entry_price)  # 1x notional cap
        if quantity <= 0:
            index += 1
            continue
        entry_notional = quantity * entry_price
        entry_fee = entry_notional * fee_rate
        last_index = min(end - 1, entry_index + max_hold_bars - 1)
        exit_index = last_index
        raw_exit = candles[last_index]["close"]
        exit_reason = "time_exit"

        for future_index in range(entry_index, last_index + 1):
            future = candles[future_index]
            if direction == "BUY":
                stop_hit = future["low"] <= stop_price
                target_hit = future["high"] >= target_price
            else:
                stop_hit = future["high"] >= stop_price
                target_hit = future["low"] <= target_price
            # Conservative OHLC assumption: stop wins if both levels trade in one bar.
            if stop_hit:
                raw_exit = stop_price
                exit_reason = "stop_loss"
                exit_index = future_index
                break
            if target_hit:
                raw_exit = target_price
                exit_reason = "target"
                exit_index = future_index
                break

        exit_price = raw_exit * (1 - slip_rate if direction == "BUY" else 1 + slip_rate)
        exit_time_ms = candles[exit_index]["close_time_ms"]
        entry_time_ms = entry_bar["open_time_ms"]
        direction_sign = 1 if direction == "BUY" else -1
        if exit_reason in ("stop_loss", "target"):
            # OHLC data cannot reveal whether a settlement at/inside the exit
            # candle occurred before or after an intrabar stop/target fill.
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
            funding_cutoff = exit_time_ms
            applied_funding = [
                event for event in funding_events
                if entry_time_ms < event["funding_time_ms"] <= funding_cutoff
            ]
            ambiguous_funding = []
        funding_cashflow = sum(
            -direction_sign * quantity * event["mark_price"] * event["funding_rate"]
            for event in applied_funding
        )
        exit_notional = quantity * exit_price
        exit_fee = exit_notional * fee_rate
        gross_pnl = quantity * (exit_price - entry_price) * (1 if direction == "BUY" else -1)
        fees = entry_fee + exit_fee
        net_pnl = gross_pnl - fees + funding_cashflow
        slippage_estimated = quantity * (raw_entry * slip_rate + raw_exit * slip_rate)
        equity_before = equity
        equity = max(0.0, equity + net_pnl)
        peak = max(peak, equity)
        drawdown = (peak - equity) / peak * 100 if peak > 0 else 0.0
        max_drawdown = max(max_drawdown, drawdown)
        trades.append({
            "direction": direction,
            "ruleset_version": signal.get("ruleset_version"),
            "signal_time_ms": candle["close_time_ms"],
            "entry_time_ms": entry_bar["open_time_ms"],
            "exit_time_ms": exit_time_ms,
            "entry_index": entry_index,
            "exit_index": exit_index,
            "entry_price": round(entry_price, 10),
            "stop_price": round(stop_price, 10),
            "target_price": round(target_price, 10),
            "exit_price": round(exit_price, 10),
            "exit_reason": exit_reason,
            "quantity": round(quantity, 10),
            "notional_at_entry": round(entry_notional, 8),
            "gross_pnl": round(gross_pnl, 8),
            "fees_paid": round(fees, 8),
            "slippage_estimated": round(slippage_estimated, 8),
            "funding_events_applied": len(applied_funding),
            "funding_events_ambiguous_omitted": len(ambiguous_funding),
            "funding_cashflow": round(funding_cashflow, 8),
            "funding_paid": round(max(0.0, -funding_cashflow), 8),
            "funding_received": round(max(0.0, funding_cashflow), 8),
            "net_pnl": round(net_pnl, 8),
            "equity_before": round(equity_before, 8),
            "equity_after": round(equity, 8),
        })
        index = exit_index + 1

    return {"trades": trades, "final_equity": equity, "max_drawdown_pct": max_drawdown}


def run_usdm_futures_walk_forward_backtest(
    candles: Iterable[dict],
    *,
    symbol: str,
    initial_equity: float = 10_000.0,
    fee_bps_per_side: float = 5.0,
    slippage_bps_per_side: float = 3.0,
    risk_per_trade: float = 0.01,
    stop_atr_multiple: float = 1.5,
    target_r_multiple: float = 2.0,
    max_hold_bars: int = 24,
    out_of_sample_fraction: float = 0.4,
    funding_events: Iterable[dict] | None = None,
) -> dict:
    """Backtest the exact #162 rules on closed 15m candles and point-in-time HTF snapshots.

    Signal is decided at candle t close; execution is no earlier than t+1 open.
    ATR14 is computed from the closed 15m candle history through t. The OOS
    segment uses the requested chronological fraction or fails if training
    history would fall below 50 bars; rules are fixed, not fitted.
    """
    normalized_symbol = str(symbol or "").strip().upper()
    if not normalized_symbol:
        raise ValueError("symbol is required")
    for name, value, minimum in (
        ("initial_equity", initial_equity, 1e-9),
        ("fee_bps_per_side", fee_bps_per_side, 0.0),
        ("slippage_bps_per_side", slippage_bps_per_side, 0.0),
        ("risk_per_trade", risk_per_trade, 1e-9),
        ("stop_atr_multiple", stop_atr_multiple, 1e-9),
        ("target_r_multiple", target_r_multiple, 1e-9),
        ("out_of_sample_fraction", out_of_sample_fraction, 0.1),
    ):
        parsed = _finite(value)
        if parsed is None or parsed < minimum:
            raise ValueError(f"{name} is outside its allowed range")
    if risk_per_trade > 0.05 or out_of_sample_fraction >= 0.8:
        raise ValueError("risk_per_trade must be <= 5% and OOS fraction must be < 80%")
    if isinstance(max_hold_bars, bool) or not isinstance(max_hold_bars, int) or not 1 <= max_hold_bars <= 200:
        raise ValueError("max_hold_bars must be an integer from 1 to 200")

    rows = list(candles or [])
    errors = _validate_candles(rows)
    if errors:
        return {"status": "invalid_data", "symbol": normalized_symbol, "data_quality": {"errors": errors[:50]}}
    if len(rows) < 100:
        return {"status": "insufficient_history", "symbol": normalized_symbol,
                "data_quality": {"completed_15m_candles": len(rows), "required_minimum": 100}}

    try:
        normalized_funding, funding_status = _normalize_funding_events(funding_events, normalized_symbol)
    except (TypeError, ValueError) as exc:
        return {"status": "invalid_data", "symbol": normalized_symbol,
                "data_quality": {"errors": [str(exc)]}}

    initial_equity = _finite(initial_equity)
    fee_bps = _finite(fee_bps_per_side)
    slip_bps = _finite(slippage_bps_per_side)
    risk_per_trade = _finite(risk_per_trade)
    stop_atr_multiple = _finite(stop_atr_multiple)
    target_r_multiple = _finite(target_r_multiple)
    out_of_sample_fraction = _finite(out_of_sample_fraction)
    split = int(len(rows) * (1 - out_of_sample_fraction))
    if split < 50 or len(rows) - split < 2:
        return {
            "status": "insufficient_history",
            "symbol": normalized_symbol,
            "data_quality": {
                "completed_15m_candles": len(rows),
                "requested_out_of_sample_fraction": out_of_sample_fraction,
                "available_training_candles": split,
                "minimum_training_candles": 50,
                "message": "The requested holdout leaves fewer than 50 training candles; the split was not silently adjusted.",
            },
        }

    atr_values = _wilder_atr_series(rows, period=14)
    train = _simulate(
        rows, 0, split, initial_equity, fee_bps, slip_bps,
        risk_per_trade, stop_atr_multiple, target_r_multiple,
        max_hold_bars, normalized_funding, atr_values,
    )
    # OOS equity starts at the original capital: in-sample results do not compound into test.
    test = _simulate(
        rows, split, len(rows), initial_equity, fee_bps, slip_bps,
        risk_per_trade, stop_atr_multiple, target_r_multiple,
        max_hold_bars, normalized_funding, atr_values,
    )
    return {
        "status": "completed",
        "symbol": normalized_symbol,
        "market": "BINANCE_USDM_FUTURES",
        "interval": "15m_execution_with_15m_1h_4h_signal_snapshots",
        "methodology": "chronological_fixed_rules_holdout",
        "ruleset_version": "usdm-mtf-candidate-v1",
        "data_quality": {
            "completed_15m_candles": len(rows),
            "train_end_index_exclusive": split,
            "out_of_sample_start_index": split,
            "strictly_increasing_contiguous_15m_candles": True,
            "atr_14_derived_from_15m_ohlc": True,
            "atr_14_method": "wilder_rma_using_closed_candles_through_signal_time",
            "atr_14_first_valid_index": 13,
            "signals_require_timestamped_closed_quality_valid_snapshots": True,
            "training_candles": split,
            "out_of_sample_candles": len(rows) - split,
            "realized_out_of_sample_fraction": round((len(rows) - split) / len(rows), 6),
            "funding_events_supplied": len(normalized_funding),
            "funding_data_status": funding_status,
        },
        "assumptions": {
            "signal_decision": "at completed candle close",
            "entry": "next 15m candle open; never same-candle execution",
            "fees": "configured taker-like fee charged on entry and exit",
            "slippage": "configured adverse slippage on both sides of each fill",
            "same_bar_stop_and_target": "stop loss assumed first",
            "drawdown": "closed-trade equity only; intra-trade unrealized drawdown is not included",
            "position_sizing": "risk budget divided by internally derived Wilder ATR14 stop distance, capped at 1x equity notional",
            "atr_stop_distance": "ATR14 is recomputed causally from closed 15m OHLC through the signal candle; caller-supplied atr_15m fields are ignored",
            "funding": (
                "supplied historical funding settlements applied using event mark prices; event completeness is not independently verified"
                if funding_status == "provided_completeness_unverified"
                else "not supplied; funding excluded and results are incomplete without historical funding"
            ),
            "liquidation": "not modeled; 1x notional cap is used to avoid leverage assumptions",
            "fills": "full fills assumed; spread, market impact and partial fills not modeled",
            "parameter_fitting": "none; provisional #162 rules and exit parameters are fixed",
        },
        "parameters": {
            "initial_equity": initial_equity,
            "fee_bps_per_side": fee_bps,
            "slippage_bps_per_side": slip_bps,
            "risk_per_trade": risk_per_trade,
            "stop_atr_multiple": stop_atr_multiple,
            "target_r_multiple": target_r_multiple,
            "max_hold_bars": max_hold_bars,
            "out_of_sample_fraction": out_of_sample_fraction,
            "realized_out_of_sample_fraction": round((len(rows) - split) / len(rows), 6),
        },
        "in_sample": _metrics(train["trades"], initial_equity, train["final_equity"], train["max_drawdown_pct"]),
        "out_of_sample": _metrics(test["trades"], initial_equity, test["final_equity"], test["max_drawdown_pct"]),
        "in_sample_trades": train["trades"],
        "out_of_sample_trades": test["trades"],
        "limitations": [
            "This is a research backtest, not evidence of future profitability or a probability forecast.",
            "Historical point-in-time snapshots must be supplied; this module does not download or invent market data.",
            (
                "Funding events were supplied and applied, but their historical completeness and source accuracy are not independently verified."
                if funding_status == "provided_completeness_unverified"
                else "Historical funding payments were not supplied and are omitted; this can materially change Futures results."
            ),
            "Exchange spread, market impact, partial fills, outages and liquidation mechanics are not modeled.",
            "The provisional #162 rules and ATR exit assumptions require independent validation and robustness checks.",
            "ATR14 is calculated inside the backtester from closed 15m OHLC; unverified caller-supplied ATR fields are not used.",
            "Maximum drawdown is measured on closed-trade equity; intra-trade unrealized drawdown is not included.",
            "The OOS segment is a single chronological holdout, not proof against all forms of data snooping.",
        ],
        "trading_enabled": False,
        "orders_created": False,
    }
