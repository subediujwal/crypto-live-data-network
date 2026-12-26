from datetime import datetime, timedelta, timezone

import app.analysis.scanner_backtest as backtest


def _candles(count=260, *, interval_ms=3_600_000, incomplete_last=False):
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    rows = []
    for index in range(count):
        open_ms = int((start + timedelta(milliseconds=interval_ms * index)).timestamp() * 1000)
        open_time = datetime.fromtimestamp(open_ms / 1000, timezone.utc).isoformat()
        close_time = datetime.fromtimestamp((open_ms + interval_ms - 1) / 1000, timezone.utc).isoformat()
        rows.append({
            "open_time": open_time,
            "close_time": close_time,
            "open": 100.0,
            "high": 101.0,
            "low": 99.0,
            "close": 100.0,
            "volume": 10.0,
            "quote_volume": 1000.0,
            "is_closed": not (incomplete_last and index == count - 1),
        })
    return rows


def test_backtest_uses_exact_btc_close_timestamps_and_reports_metrics(monkeypatch):
    candles = _candles()
    benchmark = _candles()
    candles[202]["high"] = 108.0
    candles[202]["low"] = 99.0

    def deterministic_signal(rows, indicators, benchmark_by_close, index):
        if index == 200:
            return {
                "score": 80,
                "atr": 2.0,
                "relative_strength_pct": 1.5,
                "relative_volume": 1.8,
                "rsi": 60.0,
            }
        return None

    monkeypatch.setattr(backtest, "_signal", deterministic_signal)
    report = backtest.run_walk_forward_backtest(
        candles,
        benchmark,
        symbol="TESTUSDT",
        interval="1h",
    )

    assert report["status"] == "completed"
    assert report["methodology"] == "fixed_rule_expanding_window_walk_forward"
    assert report["data_quality"]["alignment_pct"] == 100.0
    assert report["in_sample"]["trade_count"] == 1
    assert report["in_sample"]["fees_paid"] > 0
    assert report["in_sample"]["slippage_estimated"] > 0
    assert report["out_of_sample"]["trade_count"] == 0
    assert report["trades"][0]["exit_reason"] == "target"
    assert report["trades"][0]["risk_reward_target"] == 2.0


def test_backtest_assumes_stop_first_when_stop_and_target_hit_same_candle(monkeypatch):
    candles = _candles()
    benchmark = _candles()
    candles[202]["high"] = 108.0
    candles[202]["low"] = 96.0

    monkeypatch.setattr(
        backtest,
        "_signal",
        lambda rows, indicators, benchmark_by_close, index: (
            {"score": 80, "atr": 2.0, "relative_strength_pct": 1.0, "relative_volume": 1.5, "rsi": 60}
            if index == 200 else None
        ),
    )
    report = backtest.run_walk_forward_backtest(candles, benchmark, symbol="TESTUSDT", interval="1h")
    assert report["trades"][0]["exit_reason"] == "stop_loss"


def test_backtest_excludes_an_incomplete_current_candle():
    candles = _candles(251, incomplete_last=True)
    benchmark = _candles(251, incomplete_last=True)
    report = backtest.run_walk_forward_backtest(candles, benchmark, symbol="TESTUSDT", interval="1h")
    assert report["status"] == "completed"
    assert report["data_quality"]["symbol_completed_candles"] == 250
    assert report["data_quality"]["incomplete_current_candle_excluded"] is True


def test_backtest_rejects_out_of_order_candles_instead_of_sorting_them():
    candles = _candles()
    benchmark = _candles()
    candles[10], candles[11] = candles[11], candles[10]
    report = backtest.run_walk_forward_backtest(candles, benchmark, symbol="TESTUSDT", interval="1h")
    assert report["status"] == "invalid_data"
    assert "duplicate_or_out_of_order_candle_open_time" in report["data_quality"]["errors"]


def test_backtest_rejects_insufficient_history_and_benchmark_misalignment():
    short = _candles(200)
    short_btc = _candles(200)
    report = backtest.run_walk_forward_backtest(short, short_btc, symbol="TESTUSDT", interval="1h")
    assert report["status"] == "insufficient_history"

    candles = _candles()
    benchmark = _candles(250)
    for row in benchmark:
        open_time = datetime.fromisoformat(row["open_time"]) + timedelta(days=1)
        close_time = datetime.fromisoformat(row["close_time"]) + timedelta(days=1)
        row["open_time"] = open_time.isoformat()
        row["close_time"] = close_time.isoformat()
    report = backtest.run_walk_forward_backtest(candles, benchmark, symbol="TESTUSDT", interval="1h")
    assert report["status"] == "invalid_data"
    assert report["data_quality"]["minimum_alignment_pct"] == 95.0


def test_backtest_stop_gap_fills_at_worse_open(monkeypatch):
    candles = _candles()
    benchmark = _candles()
    signal_index = 200
    candles[signal_index + 1].update({"open": 100.0, "high": 101.0, "low": 99.0, "close": 100.0})
    gap_bar = candles[signal_index + 2]
    gap_bar.update({"open": 90.0, "high": 91.0, "low": 89.0, "close": 90.0})

    monkeypatch.setattr(
        backtest,
        "_signal",
        lambda rows, indicators, benchmark_by_close, index: (
            {"score": 80, "atr": 2.0, "relative_strength_pct": 1.0, "relative_volume": 1.5, "rsi": 60}
            if index == signal_index else None
        ),
    )
    report = backtest.run_walk_forward_backtest(candles, benchmark, symbol="TESTUSDT", interval="1h")
    trade = next(item for item in report["trades"] if item["signal_index"] == signal_index)

    assert trade["exit_reason"] == "stop_loss"
    assert trade["stop_gap_fill"] is True
    assert trade["exit_price"] < trade["stop_price"]
    assert trade["exit_price"] < gap_bar["open"]
