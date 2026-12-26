from copy import deepcopy

import app.analysis.futures_walk_forward_backtest as backtest


STEP = 15 * 60 * 1000


def _snapshot(direction="BUY", decision_close=None):
    bullish = direction == "BUY"
    blocks = {}
    for timeframe, interval in (("15m", STEP), ("1h", 4 * STEP), ("4h", 16 * STEP)):
        close_time = decision_close if timeframe == "15m" else ((decision_close + 1) // interval) * interval - 1
        blocks[timeframe] = {
            "close_time_ms": close_time,
            "quality_report": {"status": "valid"},
            "indicators": {
                "status": "available",
                "ema_12": {"value": 110 if bullish else 90},
                "ema_26": {"value": 100},
                "rsi_14": {"value": 60 if bullish else 40},
                "macd": {"histogram": {"value": 2 if bullish else -2}},
                "relative_volume": {"value": 1.8},
                "btc_relative_strength": {
                    "status": "available",
                    "relative_return_pct_points": 2 if bullish else -2,
                },
            },
        }
    return blocks


def _candles(count=120, direction="BUY"):
    rows = []
    for index in range(count):
        opened = 1_800_000_000_000 + index * STEP
        closed = opened + STEP - 1
        rows.append({
            "open_time_ms": opened,
            "close_time_ms": closed,
            "open": 100.0,
            "high": 107.0 if direction == "BUY" else 101.0,
            "low": 99.0 if direction == "BUY" else 93.0,
            "close": 101.0 if direction == "BUY" else 99.0,
            "is_closed": True,
            "timeframes": _snapshot(direction, closed),
        })
    return rows


def test_backtest_runs_exact_buy_rules_and_reports_oos_costs(monkeypatch):
    rows = _candles()
    result = backtest.run_usdm_futures_walk_forward_backtest(
        rows, symbol="btcusdt", fee_bps_per_side=5, slippage_bps_per_side=3
    )
    assert result["status"] == "completed"
    assert result["market"] == "BINANCE_USDM_FUTURES"
    assert result["symbol"] == "BTCUSDT"
    assert result["ruleset_version"] == "usdm-mtf-candidate-v1"
    assert result["out_of_sample"]["trade_count"] > 0
    assert result["out_of_sample"]["fees_paid"] > 0
    assert result["out_of_sample"]["slippage_estimated"] > 0
    assert result["out_of_sample_trades"][0]["direction"] == "BUY"
    first_trade = result["out_of_sample_trades"][0]
    assert first_trade["entry_time_ms"] == first_trade["signal_time_ms"] + 1
    assert result["trading_enabled"] is False
    assert result["orders_created"] is False


def test_short_candidate_is_simulated_as_a_short_position():
    result = backtest.run_usdm_futures_walk_forward_backtest(
        _candles(direction="SELL"), symbol="ETHUSDT", target_r_multiple=0.5
    )
    assert result["status"] == "completed"
    assert result["out_of_sample_trades"]
    assert result["out_of_sample_trades"][0]["direction"] == "SELL"
    assert result["out_of_sample_trades"][0]["exit_reason"] == "target"


def test_future_higher_timeframe_snapshot_is_rejected_as_lookahead():
    candle = _candles(100)[30]
    candle["timeframes"]["4h"]["close_time_ms"] = candle["close_time_ms"] + 1
    result = backtest._point_in_time_signal(candle)
    assert result["status"] == "unavailable"
    assert result["reasons"] == ["4h_lookahead_detected"]


def test_stale_higher_timeframe_snapshot_is_rejected():
    candle = _candles(100)[30]
    candle["timeframes"]["4h"]["close_time_ms"] -= 2 * 4 * 60 * 60 * 1000
    result = backtest._point_in_time_signal(candle)
    assert result["status"] == "unavailable"
    assert result["reasons"] == ["4h_snapshot_stale"]



def test_stale_15m_snapshot_is_rejected_even_within_one_interval():
    candle = _candles(100)[30]
    candle["timeframes"]["15m"]["close_time_ms"] -= STEP
    result = backtest._point_in_time_signal(candle)
    assert result["status"] == "unavailable"
    assert result["reasons"] == ["15m_snapshot_not_current"]


def test_higher_timeframe_close_timestamp_must_be_interval_aligned():
    candle = _candles(100)[30]
    candle["timeframes"]["1h"]["close_time_ms"] -= 1
    result = backtest._point_in_time_signal(candle)
    assert result["status"] == "unavailable"
    assert result["reasons"] == ["1h_snapshot_interval_misaligned"]

def test_same_bar_stop_and_target_assumes_stop_first(monkeypatch):
    rows = _candles()
    # A bar that crosses both levels is resolved against the position.
    rows[73]["low"] = 80.0
    rows[73]["high"] = 130.0
    result = backtest.run_usdm_futures_walk_forward_backtest(rows, symbol="BTCUSDT")
    assert result["out_of_sample_trades"]
    first = result["out_of_sample_trades"][0]
    assert first["exit_reason"] == "stop_loss"


def test_incomplete_or_gapped_candles_fail_closed():
    rows = _candles()
    rows[20]["is_closed"] = False
    result = backtest.run_usdm_futures_walk_forward_backtest(rows, symbol="BTCUSDT")
    assert result["status"] == "invalid_data"
    assert any("not_a_valid_closed" in error for error in result["data_quality"]["errors"])

    rows = _candles()
    rows[20]["open_time_ms"] += STEP
    rows[20]["close_time_ms"] += STEP
    result = backtest.run_usdm_futures_walk_forward_backtest(rows, symbol="BTCUSDT")
    assert result["status"] == "invalid_data"
    assert any("duplicate_out_of_order_or_gap" in error for error in result["data_quality"]["errors"])


def test_short_history_is_not_backtested():
    result = backtest.run_usdm_futures_walk_forward_backtest(_candles(99), symbol="BTCUSDT")
    assert result["status"] == "insufficient_history"


def test_backtest_ignores_unverified_external_atr_fields():
    rows = _candles()
    baseline = backtest.run_usdm_futures_walk_forward_backtest(rows, symbol="BTCUSDT")
    poisoned = deepcopy(rows)
    for candle in poisoned:
        candle["atr_15m"] = 1_000_000_000
    result = backtest.run_usdm_futures_walk_forward_backtest(poisoned, symbol="BTCUSDT")
    assert result["out_of_sample_trades"] == baseline["out_of_sample_trades"]
    assert result["data_quality"]["atr_14_derived_from_15m_ohlc"] is True
    assert result["data_quality"]["atr_14_method"] == "wilder_rma_using_closed_candles_through_signal_time"


def test_requested_oos_fraction_is_not_silently_changed_to_preserve_training_minimum():
    result = backtest.run_usdm_futures_walk_forward_backtest(
        _candles(120), symbol="BTCUSDT", out_of_sample_fraction=0.7
    )
    assert result["status"] == "insufficient_history"
    assert result["data_quality"]["requested_out_of_sample_fraction"] == 0.7
    assert result["data_quality"]["available_training_candles"] == 36
    assert result["data_quality"]["minimum_training_candles"] == 50


def test_wilder_atr_at_signal_time_is_independent_of_future_candles():
    rows = _candles(120)
    signal_index = 72
    full_values = backtest._wilder_atr_series(rows)
    prefix_values = backtest._wilder_atr_series(rows[: signal_index + 1])

    changed_future = deepcopy(rows)
    for candle in changed_future[signal_index + 1:]:
        candle["high"] *= 100
        candle["low"] /= 100
    future_changed_values = backtest._wilder_atr_series(changed_future)

    assert full_values[13] == 8.0
    assert full_values[signal_index] == prefix_values[-1]
    assert full_values[signal_index] == future_changed_values[signal_index]


def test_input_candles_are_not_mutated():
    rows = _candles()
    original = deepcopy(rows)
    backtest.run_usdm_futures_walk_forward_backtest(rows, symbol="BTCUSDT")
    assert rows == original



def test_positive_funding_is_charged_to_longs_and_credited_to_shorts():
    long_rows = _candles()
    long_rows[73]["high"] = 103.0  # Keep the position open through the entry candle.
    long_baseline = backtest.run_usdm_futures_walk_forward_backtest(long_rows, symbol="BTCUSDT")
    event = {
        "symbol": "BTCUSDT",
        "funding_time_ms": long_rows[74]["open_time_ms"] - 100,
        "funding_rate": 0.001,
        "mark_price": 100.0,
    }
    long_result = backtest.run_usdm_futures_walk_forward_backtest(
        long_rows, symbol="BTCUSDT", funding_events=[event]
    )
    long_trade = long_result["out_of_sample_trades"][0]
    baseline_trade = long_baseline["out_of_sample_trades"][0]
    assert long_trade["funding_events_applied"] == 1
    assert long_trade["funding_cashflow"] < 0
    assert long_trade["funding_paid"] > 0
    assert long_trade["net_pnl"] < baseline_trade["net_pnl"]
    assert long_result["data_quality"]["funding_data_status"] == "provided_completeness_unverified"

    short_rows = _candles(direction="SELL")
    short_rows[73]["low"] = 97.0  # Keep the short open through the entry candle.
    short_event = {**event, "funding_time_ms": short_rows[74]["open_time_ms"] - 100}
    short_result = backtest.run_usdm_futures_walk_forward_backtest(
        short_rows, symbol="BTCUSDT", funding_events=[short_event]
    )
    short_trade = short_result["out_of_sample_trades"][0]
    assert short_trade["funding_cashflow"] > 0
    assert short_trade["funding_received"] > 0


def test_funding_events_at_entry_are_not_applied_but_exit_time_is_inclusive():
    rows = _candles()
    rows[73]["high"] = 103.0  # Avoid stop/target so this is a time exit at candle close.
    entry_time = rows[73]["open_time_ms"]
    exit_time = rows[73]["close_time_ms"]
    events = [
        {"funding_time_ms": entry_time, "funding_rate": 0.001, "mark_price": 100},
        {"funding_time_ms": exit_time, "funding_rate": 0.001, "mark_price": 100},
    ]
    result = backtest.run_usdm_futures_walk_forward_backtest(
        rows, symbol="BTCUSDT", funding_events=events, max_hold_bars=1
    )
    trade = result["out_of_sample_trades"][0]
    assert trade["funding_events_applied"] == 1
    assert trade["funding_events_ambiguous_omitted"] == 0


def test_malformed_or_out_of_order_funding_events_fail_closed():
    rows = _candles()
    invalid = [
        {"funding_time_ms": rows[73]["open_time_ms"] + 10, "funding_rate": 0.001, "mark_price": 0},
    ]
    result = backtest.run_usdm_futures_walk_forward_backtest(rows, symbol="BTCUSDT", funding_events=invalid)
    assert result["status"] == "invalid_data"

    stamp = rows[73]["open_time_ms"] + 100
    duplicate = [
        {"funding_time_ms": stamp, "funding_rate": 0.001, "mark_price": 100},
        {"funding_time_ms": stamp, "funding_rate": 0.001, "mark_price": 100},
    ]
    result = backtest.run_usdm_futures_walk_forward_backtest(rows, symbol="BTCUSDT", funding_events=duplicate)
    assert result["status"] == "invalid_data"
    assert "strictly increasing" in result["data_quality"]["errors"][0]


def test_funding_event_for_different_symbol_is_rejected():
    rows = _candles()
    event = {
        "symbol": "ETHUSDT",
        "funding_time_ms": rows[73]["open_time_ms"] + 100,
        "funding_rate": 0.001,
        "mark_price": 100,
    }
    result = backtest.run_usdm_futures_walk_forward_backtest(
        rows, symbol="BTCUSDT", funding_events=[event], target_r_multiple=0.5
    )
    assert result["status"] == "invalid_data"


def test_funding_settlement_inside_intrabar_exit_candle_is_marked_ambiguous():
    rows = _candles()
    rows[73]["high"] = 103.0
    event = {
        "funding_time_ms": rows[74]["open_time_ms"] + 100,
        "funding_rate": 0.001,
        "mark_price": 100.0,
    }
    result = backtest.run_usdm_futures_walk_forward_backtest(
        rows, symbol="BTCUSDT", funding_events=[event], target_r_multiple=0.5
    )
    trade = result["out_of_sample_trades"][0]
    assert trade["exit_reason"] == "target"
    assert trade["funding_events_applied"] == 0
    assert trade["funding_events_ambiguous_omitted"] == 1
