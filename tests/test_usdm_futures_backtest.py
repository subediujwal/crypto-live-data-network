from copy import deepcopy

import pytest

import app.analysis.usdm_futures_backtest as backtest


START_MS = 1_767_225_600_000


def _candles(interval, count, *, incomplete_last=False, price_offset=0.0):
    step = backtest.INTERVAL_MS[interval]
    rows = []
    for index in range(count):
        open_ms = START_MS + index * step
        close = 100.0 + price_offset + index * 0.01
        rows.append({
            "open_time_ms": open_ms,
            "close_time_ms": open_ms + step - 1,
            "open": close - 0.1,
            "high": close + 1.0,
            "low": close - 1.0,
            "close": close,
            "volume": 10.0 + (index % 7),
            "is_closed": not (incomplete_last and index == count - 1),
        })
    return rows


def _market_data():
    symbol = {
        "15m": _candles("15m", 640),
        "1h": _candles("1h", 160),
        "4h": _candles("4h", 40),
    }
    btc = {
        "15m": _candles("15m", 640, price_offset=20.0),
        "1h": _candles("1h", 160, price_offset=20.0),
        "4h": _candles("4h", 40, price_offset=20.0),
    }
    return symbol, btc


def test_historical_validator_requires_closed_contiguous_ohlcv():
    rows = _candles("15m", 40, incomplete_last=True)
    normalized, report = backtest.validate_historical_candles(rows, "15m")
    assert report["status"] == "valid"
    assert len(normalized) == 39
    assert report["excluded_incomplete_final_bars"] == 1

    gap = _candles("15m", 40)
    gap.pop(10)
    _, gap_report = backtest.validate_historical_candles(gap, "15m")
    assert gap_report["status"] == "invalid_data"
    assert "missing_or_misaligned_candle_interval" in gap_report["reasons"]

    unclosed_middle = _candles("15m", 40)
    unclosed_middle[10]["is_closed"] = False
    _, middle_report = backtest.validate_historical_candles(unclosed_middle, "15m")
    assert middle_report["status"] == "invalid_data"
    assert "row_10_not_closed" in middle_report["reasons"]


def test_backtest_rejects_benchmark_timestamp_mismatch_and_insufficient_history():
    symbol, btc = _market_data()
    btc["1h"] = _candles("1h", 160, price_offset=20.0)
    btc["1h"][0]["open_time_ms"] += backtest.INTERVAL_MS["1h"]
    btc["1h"][0]["close_time_ms"] += backtest.INTERVAL_MS["1h"]
    mismatch = backtest.run_usdm_futures_backtest("ETHUSDT", symbol, btc)
    assert mismatch["status"] == "invalid_data"
    assert mismatch["data_quality"]["timestamp_alignment"]["1h"]["aligned"] is False

    symbol, btc = _market_data()
    symbol["4h"] = _candles("4h", 20)
    btc["4h"] = _candles("4h", 20, price_offset=20.0)
    short = backtest.run_usdm_futures_backtest("ETHUSDT", symbol, btc)
    assert short["status"] == "insufficient_history"


def test_long_backtest_enters_next_bar_and_applies_fees_and_slippage(monkeypatch):
    symbol, btc = _market_data()
    symbol["15m"][201]["high"] = 108.0
    symbol["15m"][201]["low"] = 99.0

    def signal_at(index, *args, **kwargs):
        if index == 200:
            return {"status": "candidate", "signal": "BUY", "atr_14": 2.0, "reasons": ["test_long"]}
        return {"status": "wait", "signal": "WAIT", "atr_14": None, "reasons": []}

    monkeypatch.setattr(backtest, "_point_in_time_signal", signal_at)
    report = backtest.run_usdm_futures_backtest("ETHUSDT", symbol, btc)
    assert report["status"] == "completed"
    trade = report["trades"][0]
    assert trade["side"] == "long"
    assert trade["signal_index"] == 200
    assert trade["entry_index"] == 201
    assert trade["signal_time_ms"] == symbol["15m"][200]["close_time_ms"]
    assert trade["entry_time_ms"] == symbol["15m"][201]["open_time_ms"]
    assert trade["exit_reason"] == "target"
    assert trade["fees_paid"] > 0
    assert trade["slippage_estimated"] > 0
    assert trade["net_pnl"] < trade["gross_pnl_after_slippage"]
    assert report["execution_assumptions"]["funding_costs_modelled"] is False
    assert report["performance_claim_allowed"] is False
    assert report["strategy_validation_status"] == "insufficient_out_of_sample_trades"
    assert report["out_of_sample"]["trade_count"] == 0
    assert report["trading_enabled"] is False
    assert report["orders_created"] is False


def test_short_backtest_supports_short_pnl_and_stop_first_intrabar(monkeypatch):
    symbol, btc = _market_data()
    symbol["15m"][201]["high"] = 108.0
    symbol["15m"][201]["low"] = 90.0

    def signal_at(index, *args, **kwargs):
        if index == 200:
            return {"status": "candidate", "signal": "SELL", "atr_14": 2.0, "reasons": ["test_short"]}
        return {"status": "wait", "signal": "WAIT", "atr_14": None, "reasons": []}

    monkeypatch.setattr(backtest, "_point_in_time_signal", signal_at)
    report = backtest.run_usdm_futures_backtest("ETHUSDT", symbol, btc)
    trade = report["trades"][0]
    assert trade["side"] == "short"
    assert trade["signal"] == "SELL"
    assert trade["exit_reason"] == "stop_loss"
    assert trade["net_pnl"] < 0


def test_backtest_rejects_stale_higher_timeframe_prefix(monkeypatch):
    symbol, btc = _market_data()
    symbol["4h"] = symbol["4h"][:-2]
    btc["4h"] = btc["4h"][:-2]
    close_times = {
        interval: [row["close_time_ms"] for row in rows]
        for interval, rows in symbol.items()
    }
    result = backtest._point_in_time_signal(
        639,
        symbol["15m"][-1]["close_time_ms"],
        symbol,
        btc,
        close_times,
        {interval: {} for interval in backtest.REQUIRED_TIMEFRAMES},
    )
    assert result["status"] == "unavailable"
    assert result["reasons"] == ["4h_stale_as_of_signal_time"]


@pytest.mark.parametrize(
    "kwargs",
    [
        {"risk_per_trade": 0.06},
        {"max_leverage": 2.1},
        {"max_hold_bars": 0},
        {"folds": 1},
        {"fee_bps_per_side": -1},
    ],
)
def test_backtest_rejects_unsafe_execution_parameters(kwargs):
    symbol, btc = _market_data()
    with pytest.raises(ValueError):
        backtest.run_usdm_futures_backtest("ETHUSDT", symbol, btc, **kwargs)



def test_point_in_time_signal_is_unchanged_by_future_candle_mutations():
    symbol, btc = _market_data()
    index = 600
    as_of = symbol["15m"][index]["close_time_ms"]
    close_times = {
        interval: [row["close_time_ms"] for row in rows]
        for interval, rows in symbol.items()
    }
    baseline = backtest._point_in_time_signal(
        index, as_of, symbol, btc, close_times,
        {interval: {} for interval in backtest.REQUIRED_TIMEFRAMES},
    )

    future_symbol = deepcopy(symbol)
    future_btc = deepcopy(btc)
    for interval in backtest.REQUIRED_TIMEFRAMES:
        prefix_end = backtest.bisect_right(close_times[interval], as_of)
        for rows in (future_symbol[interval], future_btc[interval]):
            for row in rows[prefix_end:]:
                row["open"] = 50_000.0
                row["high"] = 60_000.0
                row["low"] = 40_000.0
                row["close"] = 55_000.0
                row["volume"] = 1_000_000.0

    mutated = backtest._point_in_time_signal(
        index, as_of, future_symbol, future_btc, close_times,
        {interval: {} for interval in backtest.REQUIRED_TIMEFRAMES},
    )
    assert mutated["signal"] == baseline["signal"]
    assert mutated["status"] == baseline["status"]
    assert mutated.get("evidence") == baseline.get("evidence")
    assert mutated["atr_14"] == baseline["atr_14"]



def test_short_target_trade_has_positive_short_side_pnl(monkeypatch):
    symbol, btc = _market_data()
    symbol["15m"][201]["high"] = 103.0
    symbol["15m"][201]["low"] = 90.0

    def signal_at(index, *args, **kwargs):
        if index == 200:
            return {"status": "candidate", "signal": "SELL", "atr_14": 2.0, "reasons": ["test_short_target"]}
        return {"status": "wait", "signal": "WAIT", "atr_14": None, "reasons": []}

    monkeypatch.setattr(backtest, "_point_in_time_signal", signal_at)
    report = backtest.run_usdm_futures_backtest("ETHUSDT", symbol, btc)
    trade = report["trades"][0]
    assert trade["side"] == "short"
    assert trade["exit_reason"] == "target"
    assert trade["net_pnl"] > 0



def test_full_backtest_runs_existing_indicators_and_eligibility_without_claiming_performance():
    symbol, btc = _market_data()
    report = backtest.run_usdm_futures_backtest("ETHUSDT", symbol, btc)
    assert report["status"] == "completed"
    assert report["signal_observations"]["observations"] == 640
    assert report["strategy_ruleset_version"] == "usdm-mtf-candidate-v2"
    assert report["execution_model_version"] == "usdm-mtf-candidate-v2-execution-v1"
    assert report["performance_claim_allowed"] is False
    assert report["live_verified"] is False
    assert report["trading_enabled"] is False



def test_backtest_bounds_history_length_to_control_compute_cost():
    symbol, btc = _market_data()
    symbol["15m"] = _candles("15m", backtest.MAX_HISTORICAL_BARS + 1)
    btc["15m"] = _candles("15m", backtest.MAX_HISTORICAL_BARS + 1, price_offset=20.0)
    report = backtest.run_usdm_futures_backtest("ETHUSDT", symbol, btc)
    assert report["status"] == "history_limit_exceeded"
    assert report["data_quality"]["symbol"]["15m"]["maximum_bars"] == backtest.MAX_HISTORICAL_BARS


def test_oos_positions_continue_across_reporting_period_boundaries(monkeypatch):
    symbol, btc = _market_data()
    signal_index = 424  # Inside the first OOS reporting period.
    symbol["15m"][427]["high"] = 120.0
    symbol["15m"][427]["low"] = 103.5

    def signal_at(index, *args, **kwargs):
        if index == signal_index:
            return {"status": "candidate", "signal": "BUY", "atr_14": 2.0, "reasons": ["period_boundary_test"]}
        return {"status": "wait", "signal": "WAIT", "atr_14": None, "reasons": []}

    monkeypatch.setattr(backtest, "_point_in_time_signal", signal_at)
    report = backtest.run_usdm_futures_backtest("ETHUSDT", symbol, btc, folds=3)
    trade = next(item for item in report["trades"] if item["signal_index"] == signal_index)

    assert trade["segment"] == "out_of_sample"
    assert trade["exit_index"] == 427
    assert trade["exit_reason"] == "target"
    assert report["out_of_sample_periods"][0]["trade_count"] == 1
    assert report["out_of_sample_period_policy"].startswith("one_continuous_OOS_simulation")


def test_position_size_includes_planned_stop_slippage_and_both_fees(monkeypatch):
    symbol, btc = _market_data()
    signal_index = 400

    def signal_at(index, *args, **kwargs):
        if index == signal_index:
            return {"status": "candidate", "signal": "BUY", "atr_14": 2.0, "reasons": ["all_in_risk_test"]}
        return {"status": "wait", "signal": "WAIT", "atr_14": None, "reasons": []}

    monkeypatch.setattr(backtest, "_point_in_time_signal", signal_at)
    report = backtest.run_usdm_futures_backtest("ETHUSDT", symbol, btc)
    trade = next(item for item in report["trades"] if item["signal_index"] == signal_index)

    assert trade["all_in_risk_at_planned_stop"] <= trade["risk_budget"] + 1e-7
    assert trade["all_in_risk_at_planned_stop"] == pytest.approx(trade["risk_budget"], abs=1e-7)
    assert trade["all_in_risk_at_planned_stop"] > trade["price_risk_at_stop"]
    assert trade["risk_at_stop"] == trade["all_in_risk_at_planned_stop"]


@pytest.mark.parametrize("direction", ["BUY", "SELL"])
def test_stop_gaps_fill_at_the_worse_open_price(direction, monkeypatch):
    symbol, btc = _market_data()
    signal_index = 400
    gap_bar = symbol["15m"][402]
    if direction == "BUY":
        gap_bar.update({"open": 90.0, "high": 91.0, "low": 89.0, "close": 90.0})
    else:
        gap_bar.update({"open": 120.0, "high": 121.0, "low": 119.0, "close": 120.0})

    def signal_at(index, *args, **kwargs):
        if index == signal_index:
            return {"status": "candidate", "signal": direction, "atr_14": 2.0, "reasons": ["stop_gap_test"]}
        return {"status": "wait", "signal": "WAIT", "atr_14": None, "reasons": []}

    monkeypatch.setattr(backtest, "_point_in_time_signal", signal_at)
    report = backtest.run_usdm_futures_backtest("ETHUSDT", symbol, btc)
    trade = next(item for item in report["trades"] if item["signal_index"] == signal_index)

    assert trade["exit_reason"] == "stop_loss"
    if direction == "BUY":
        assert trade["exit_price"] < trade["stop_price"]
        assert trade["exit_price"] < gap_bar["open"]
    else:
        assert trade["exit_price"] > trade["stop_price"]
        assert trade["exit_price"] > gap_bar["open"]


def test_backtest_passes_symbol_identity_to_benchmark_self_comparison(monkeypatch):
    symbol, _ = _market_data()
    observed = []

    def capture(timeframes, *, symbol, benchmark_symbol):
        observed.append((symbol, benchmark_symbol))
        return {
            "status": "wait",
            "signal": "WAIT",
            "signal_eligible": False,
            "reasons": ["test_no_candidate"],
        }

    monkeypatch.setattr(backtest, "evaluate_futures_research_signal", capture)
    report = backtest.run_usdm_futures_backtest("BTCUSDT", symbol, symbol)

    assert report["status"] == "completed"
    assert observed
    assert set(observed) == {("BTCUSDT", "BTCUSDT")}


def _flat_execution_candles(count=5):
    step = backtest.INTERVAL_MS["15m"]
    return [
        {
            "open_time_ms": START_MS + index * step,
            "close_time_ms": START_MS + (index + 1) * step - 1,
            "open": 100.0,
            "high": 100.5,
            "low": 99.5,
            "close": 100.0,
            "volume": 100.0,
            "is_closed": True,
        }
        for index in range(count)
    ]


def _simulate_funding_trade(side, events, candles=None):
    candles = candles or _flat_execution_candles()
    signals = [
        {"status": "candidate", "signal": side, "atr_14": 1.0, "reasons": ["funding_test"]}
    ] + [
        {"status": "wait", "signal": "WAIT", "atr_14": None, "reasons": []}
        for _ in candles[1:]
    ]
    return backtest._simulate_segment(
        candles, signals, 0, len(candles), 10_000.0,
        symbol="ETHUSDT",
        fee_bps_per_side=0.0,
        slippage_bps_per_side=0.0,
        risk_per_trade=0.01,
        max_leverage=1.0,
        stop_atr_multiple=10.0,
        target_r_multiple=10.0,
        max_hold_bars=2,
        funding_events=events,
    )


def test_funding_cashflow_is_applied_with_correct_long_short_sign():
    candles = _flat_execution_candles()
    event = {
        "symbol": "ETHUSDT",
        "funding_time_ms": candles[1]["open_time_ms"] + 1,
        "funding_rate": 0.001,
        "mark_price": 100.0,
    }
    long = _simulate_funding_trade("BUY", [event], candles)["trades"][0]
    short = _simulate_funding_trade("SELL", [event], candles)["trades"][0]

    assert long["funding_cashflow"] == pytest.approx(-1.0)
    assert long["funding_paid"] == pytest.approx(1.0)
    assert long["funding_received"] == 0.0
    assert long["net_pnl"] == pytest.approx(-1.0)
    assert short["funding_cashflow"] == pytest.approx(1.0)
    assert short["funding_received"] == pytest.approx(1.0)
    assert short["funding_paid"] == 0.0
    assert short["net_pnl"] == pytest.approx(1.0)


def test_funding_at_entry_is_excluded_and_funding_inside_stop_candle_is_ambiguous():
    candles = _flat_execution_candles()
    entry_time = candles[1]["open_time_ms"]
    exit_time = candles[2]["close_time_ms"]
    events = [
        {"symbol": "ETHUSDT", "funding_time_ms": entry_time, "funding_rate": 0.001, "mark_price": 100.0},
        {"symbol": "ETHUSDT", "funding_time_ms": exit_time, "funding_rate": 0.001, "mark_price": 100.0},
    ]
    time_exit = _simulate_funding_trade("BUY", events, candles)["trades"][0]
    assert time_exit["funding_events_applied"] == 1
    assert time_exit["funding_cashflow"] < 0

    stop_candles = _flat_execution_candles()
    stop_candles[2].update({"low": 80.0, "close": 85.0})
    ambiguous_event = {
        "symbol": "ETHUSDT",
        "funding_time_ms": stop_candles[2]["open_time_ms"] + 1,
        "funding_rate": 0.001,
        "mark_price": 100.0,
    }
    stopped = _simulate_funding_trade("BUY", [ambiguous_event], stop_candles)["trades"][0]
    assert stopped["exit_reason"] == "stop_loss"
    assert stopped["funding_events_applied"] == 0
    assert stopped["funding_events_ambiguous_omitted"] == 1
    assert stopped["funding_cashflow"] == 0.0


def test_public_backtest_reports_funding_provenance_and_version(monkeypatch):
    symbol, btc = _market_data()
    monkeypatch.setattr(
        backtest,
        "_point_in_time_signal",
        lambda *args, **kwargs: {"status": "wait", "signal": "WAIT", "atr_14": None, "reasons": []},
    )
    events = [{
        "symbol": "ETHUSDT",
        "funding_time_ms": START_MS + 1,
        "funding_rate": 0.0001,
        "mark_price": 100.0,
    }]
    report = backtest.run_usdm_futures_backtest("ETHUSDT", symbol, btc, funding_events=events)

    assert report["status"] == "completed"
    assert report["execution_model_version"] == "usdm-mtf-candidate-v2-execution-v2"
    assert report["data_quality"]["funding"]["status"] == "provided_completeness_unverified"
    assert report["funding"]["events_supplied"] == 1
    assert report["funding"]["completeness_verified"] is False
    assert report["execution_assumptions"]["funding_costs_modelled"] is True


def test_funding_events_reject_symbol_mismatch_and_duplicate_timestamps():
    with pytest.raises(ValueError, match="symbol does not match"):
        backtest._normalize_funding_events(
            [{"symbol": "BTCUSDT", "funding_time_ms": 1, "funding_rate": 0.001, "mark_price": 100}],
            "ETHUSDT",
        )
    with pytest.raises(ValueError, match="strictly increasing"):
        backtest._normalize_funding_events(
            [
                {"symbol": "ETHUSDT", "funding_time_ms": 1, "funding_rate": 0.001, "mark_price": 100},
                {"symbol": "ETHUSDT", "funding_time_ms": 1, "funding_rate": 0.002, "mark_price": 100},
            ],
            "ETHUSDT",
        )
