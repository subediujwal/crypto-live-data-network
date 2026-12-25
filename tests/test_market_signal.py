from datetime import datetime, timedelta, timezone

import pytest

from app.analysis.market_signal import build_market_signal_report


def _iso(value):
    return value.isoformat()


def _analysis(trend="bullish", rsi=60.0, macd=1.0, breakout="bullish", structure="higher_highs_higher_lows"):
    return {
        "sample_size": 100, "completed_candles_only": True, "trend": trend,
        "rsi_14": rsi, "macd_histogram": macd, "breakout": breakout,
        "market_structure": structure, "atr_14": 10.0,
        "support_levels": [90.0], "resistance_levels": [110.0],
    }


def _report(direction="bullish", *, missing=None, stale_trade=False, fallback=False):
    now = datetime.now(timezone.utc)
    rows = []
    for interval in ("1h", "4h", "1d"):
        if interval == missing:
            rows.append({"timeframe": interval, "data_status": "unavailable", "error": "test missing"})
            continue
        bullish = direction == "bullish"
        rows.append({
            "timeframe": interval, "exchange": "binance", "symbol": "BTCUSDT",
            "source": "Binance Spot OHLCV", "source_url": "https://data-api.binance.vision/api/v3/klines",
            "source_timestamp": _iso(now - timedelta(minutes=1)), "received_at": _iso(now),
            "completion_time_reference": "exchange_server_time",
            "completed_candles_only": True, "candle_continuity": "verified",
            "analysis": _analysis(
                "bullish" if bullish else "bearish", 60.0 if bullish else 40.0,
                1.0 if bullish else -1.0, "bullish" if bullish else "bearish",
                "higher_highs_higher_lows" if bullish else "lower_highs_lower_lows",
            ),
        })
    trade_time = now - timedelta(seconds=120 if stale_trade else 2)
    trade = {
        "exchange": "binance", "symbol": "BTCUSDT", "price": "100",
        "source": "Binance Spot recent public trade",
        "source_url": "https://api.binance.com/api/v3/trades?symbol=BTCUSDT",
        "source_timestamp": _iso(trade_time), "received_at": _iso(now),
        "data_status": "stale_trade" if stale_trade else "verified_recent_trade",
        "live_verified": not stale_trade,
        "freshness": {"age_ms": 120000 if stale_trade else 2000, "max_age_ms": 30000},
    }
    return {
        "symbol": "BTCUSDT", "exchange": "binance", "fallback_used": fallback,
        "generated_at": _iso(now), "live_verified": not stale_trade,
        "market_observation": trade, "timeframes": rows,
    }


def test_bullish_scenario_requires_three_completed_timeframes_and_fresh_trade():
    report = build_market_signal_report("BTCUSDT", _report("bullish"))
    assert report["signal"] == "BUY"
    assert report["signal_direction"] == "bullish"
    assert report["scenarios"]["bullish"]["status"] == "conditional"
    assert report["scenarios"]["bullish"]["activation_condition"].startswith("A completed 4h candle")
    assert report["current_market"]["live_verified"] is True
    assert report["execution_enabled"] is False
    assert report["is_trading_signal"] is False


def test_bearish_scenario_is_a_conditional_sell_research_case():
    report = build_market_signal_report("BTCUSDT", _report("bearish"))
    assert report["signal"] == "SELL"
    assert report["signal_direction"] == "bearish"
    assert report["scenarios"]["bearish"]["status"] == "conditional"
    assert report["scenarios"]["bullish"] is None


def test_bullish_levels_use_support_below_live_trade_and_nearest_resistance():
    source = _report("bullish")
    four_hour = next(row for row in source["timeframes"] if row["timeframe"] == "4h")
    four_hour["analysis"]["support_levels"] = [105.0, 90.0]
    four_hour["analysis"]["resistance_levels"] = [120.0, 110.0]

    report = build_market_signal_report("BTCUSDT", source)
    scenario = report["scenarios"]["bullish"]
    assert report["signal"] == "BUY"
    assert scenario["entry_reference_range"]["trigger"] == 110.0
    assert scenario["invalidation_level"] == 90.0
    assert scenario["invalidation_level"] < 100.0


def test_bearish_levels_use_resistance_above_live_trade_and_nearest_support():
    source = _report("bearish")
    four_hour = next(row for row in source["timeframes"] if row["timeframe"] == "4h")
    four_hour["analysis"]["support_levels"] = [80.0, 90.0]
    four_hour["analysis"]["resistance_levels"] = [95.0, 110.0]

    report = build_market_signal_report("BTCUSDT", source)
    scenario = report["scenarios"]["bearish"]
    assert report["signal"] == "SELL"
    assert scenario["entry_reference_range"]["trigger"] == 90.0
    assert scenario["invalidation_level"] == 110.0
    assert scenario["invalidation_level"] > 100.0


def test_missing_timeframe_returns_hold_without_scenario():
    report = build_market_signal_report("BTCUSDT", _report("bullish", missing="1d"))
    assert report["signal"] == "HOLD"
    assert report["research_status"] == "no_opportunity"
    assert report["scenarios"] == {"bullish": None, "bearish": None}
    assert report["data_quality"]["candle_coverage"] == "incomplete"


def test_stale_trade_never_produces_directional_scenario():
    report = build_market_signal_report("BTCUSDT", _report("bullish", stale_trade=True))
    assert report["signal"] == "HOLD"
    assert report["current_market"]["price"] is None
    assert report["scenarios"]["bullish"] is None


def test_mixed_venue_fallback_is_ineligible():
    report = build_market_signal_report("BTCUSDT", _report("bullish", fallback=True))
    assert report["signal"] == "HOLD"
    assert report["scenarios"]["bullish"] is None


def test_stale_completed_candles_are_rejected():
    source = _report("bullish")
    source["timeframes"][0]["source_timestamp"] = _iso(datetime.now(timezone.utc)-timedelta(hours=5))
    report = build_market_signal_report("BTCUSDT", source)
    assert report["signal"] == "HOLD"
    assert report["timeframes"][0]["data_status"] == "unavailable"


def test_invalid_quote_pair_is_rejected():
    with pytest.raises(ValueError):
        build_market_signal_report("BTCEUR", _report("bullish"))


def test_incomplete_momentum_or_structure_returns_hold():
    source = _report("bullish")
    source["timeframes"][0]["analysis"]["macd_histogram"] = -1
    source["timeframes"][1]["analysis"]["macd_histogram"] = -1
    source["timeframes"][1]["analysis"]["market_structure"] = "mixed"
    source["timeframes"][1]["analysis"]["breakout"] = "none"
    source["timeframes"][2]["analysis"]["market_structure"] = "mixed"
    source["timeframes"][2]["analysis"]["breakout"] = "none"
    report = build_market_signal_report("BTCUSDT", source)
    assert report["signal"] == "HOLD"


def test_stale_candle_receipt_is_rejected_even_when_source_close_is_recent():
    source = _report("bullish")
    old_receipt = datetime.now(timezone.utc) - timedelta(seconds=90)
    source["timeframes"][0]["received_at"] = _iso(old_receipt)
    report = build_market_signal_report("BTCUSDT", source)
    assert report["signal"] == "HOLD"
    assert report["timeframes"][0]["data_status"] == "unavailable"


def test_trade_event_must_be_consistent_with_its_receipt_time():
    source = _report("bullish")
    now = datetime.now(timezone.utc)
    source["market_observation"]["received_at"] = _iso(now - timedelta(seconds=90))
    report = build_market_signal_report("BTCUSDT", source)
    assert report["signal"] == "HOLD"
    assert report["current_market"]["live_verified"] is False


def test_scenario_is_withheld_when_entry_range_would_cross_zero():
    source = _report("bullish")
    for row in source["timeframes"]:
        row["analysis"]["resistance_levels"] = [0.2]
        row["analysis"]["support_levels"] = [0.01]
        row["analysis"]["atr_14"] = 10
    source["market_observation"]["price"] = "0.1"
    report = build_market_signal_report("BTCUSDT", source)
    assert report["signal"] == "HOLD"
    assert report["scenarios"]["bullish"] is None


def test_local_clock_candle_completion_reference_returns_hold():
    source = _report("bullish")
    source["timeframes"][0]["completion_time_reference"] = "local_receipt_time"
    report = build_market_signal_report("BTCUSDT", source)
    assert report["signal"] == "HOLD"
    assert report["scenarios"] == {"bullish": None, "bearish": None}
    assert any("Binance server time" in reason for reason in report["data_quality"]["reasons"])


def test_malformed_candle_source_timestamp_returns_hold():
    source = _report("bullish")
    source["timeframes"][1]["source_timestamp"] = "not-an-iso-timestamp"
    report = build_market_signal_report("BTCUSDT", source)
    assert report["signal"] == "HOLD"
    assert report["timeframes"][1]["data_status"] == "unavailable"


def test_non_finite_momentum_indicators_cannot_create_directional_scenario():
    source = _report("bullish")
    for row in source["timeframes"]:
        row["analysis"]["rsi_14"] = float("nan")
        row["analysis"]["macd_histogram"] = float("inf")
    report = build_market_signal_report("BTCUSDT", source)
    assert report["signal"] == "HOLD"
    assert report["scenarios"] == {"bullish": None, "bearish": None}


def test_malformed_trade_price_returns_hold_without_reference_price():
    source = _report("bullish")
    source["market_observation"]["price"] = "NaN"
    report = build_market_signal_report("BTCUSDT", source)
    assert report["signal"] == "HOLD"
    assert report["current_market"]["price"] is None
    assert report["current_market"]["live_verified"] is False


def test_insufficient_completed_candle_sample_returns_hold():
    source = _report("bullish")
    source["timeframes"][0]["analysis"]["sample_size"] = 20
    report = build_market_signal_report("BTCUSDT", source)
    assert report["signal"] == "HOLD"
    assert report["timeframes"][0]["data_status"] == "unavailable"
    assert report["scenarios"]["bullish"] is None


@pytest.mark.parametrize("field", ["support_levels", "resistance_levels"])
@pytest.mark.parametrize("value", [None, 5, "110", {"110": 1}])
def test_malformed_price_levels_return_hold(field, value):
    source = _report("bullish")
    source["timeframes"][1]["analysis"][field] = value
    report = build_market_signal_report("BTCUSDT", source)
    assert report["signal"] == "HOLD"
    assert report["timeframes"][1]["data_status"] == "unavailable"


def test_fractional_sample_size_returns_hold():
    source = _report("bullish")
    source["timeframes"][0]["analysis"]["sample_size"] = 34.5
    assert build_market_signal_report("BTCUSDT", source)["signal"] == "HOLD"


@pytest.mark.parametrize("index,hours", [(0, 1), (1, 4), (2, 24)])
def test_candle_window_missing_the_latest_completed_candle_returns_hold(index, hours):
    source = _report("bullish")
    late = datetime.now(timezone.utc) - timedelta(hours=hours, minutes=2)
    source["timeframes"][index]["source_timestamp"] = _iso(late)
    assert build_market_signal_report("BTCUSDT", source)["signal"] == "HOLD"


def test_provider_restriction_flag_overrides_complete_evidence():
    source = _report("bullish")
    source["restricted_provider"] = True
    assert build_market_signal_report("BTCUSDT", source)["signal"] == "HOLD"


def test_duplicate_timeframe_rows_return_hold():
    source = _report("bullish")
    source["timeframes"].append(dict(source["timeframes"][0]))
    assert build_market_signal_report("BTCUSDT", source)["signal"] == "HOLD"


@pytest.mark.parametrize("field", ["support_levels", "resistance_levels"])
@pytest.mark.parametrize("bad", [None, "110", True, float("nan"), float("inf"), 0, -5, [], {}, 10**400])
def test_one_malformed_level_among_valid_ones_returns_hold(field, bad):
    source = _report("bullish")
    source["timeframes"][1]["analysis"][field] = [90.0, bad, 110.0]
    report = build_market_signal_report("BTCUSDT", source)
    assert report["signal"] == "HOLD"
    assert report["timeframes"][1]["data_status"] == "unavailable"


@pytest.mark.parametrize("value", [None, "not_checked"])
def test_rows_without_verified_continuity_return_hold(value):
    source = _report("bullish")
    source["timeframes"][2]["candle_continuity"] = value
    assert build_market_signal_report("BTCUSDT", source)["signal"] == "HOLD"


def test_unfetched_window_reports_its_own_error_not_a_server_time_failure():
    source = _report("bullish")
    source["timeframes"][1] = {
        "timeframe": "4h", "exchange": "binance", "data_status": "unavailable",
        "insufficient_evidence": True, "error": "Candle history is missing intervals.",
    }
    reasons = build_market_signal_report("BTCUSDT", source)["data_quality"]["reasons"]
    assert "4h: Candle history is missing intervals." in reasons
    assert not any("server time" in reason for reason in reasons)


def test_aggregate_request_deadline_forces_hold_with_clear_reason():
    source = _report("bullish")
    source["request_deadline_exceeded"] = True

    report = build_market_signal_report("BTCUSDT", source)

    assert report["signal"] == "HOLD"
    assert report["scenarios"] == {"bullish": None, "bearish": None}
    assert any("aggregate request deadline expired" in reason for reason in report["data_quality"]["reasons"])
