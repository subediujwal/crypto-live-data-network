from app.analysis.scan_coverage import build_scan_coverage


def _scan():
    return {
        "scan_started_at": "2026-12-26T00:00:00+00:00",
        "scan_completed_at": "2026-12-26T00:00:03+00:00",
        "quote_asset": "USDT",
        "asset_universe": {
            "source": "CoinLore",
            "raw_asset_row_count": 120,
            "discovered_asset_count": 100,
            "received_at": "2026-12-26T00:00:01+00:00",
        },
        "venue_snapshot": {"received_at": "2026-12-26T00:00:02+00:00"},
        "binance_pair_universe": {
            "market_rows_received": 150,
            "valid_market_rows": 140,
            "active_spot_quote_markets": 100,
            "eligible_pairs_discovered": 80,
            "pairs_returned": 60,
            "discovery_status": "complete",
        },
    }


def _complete_candidate(symbol, status="ranked"):
    return {
        "symbol": symbol,
        "technical_analysis": {
            "status": status,
            "timeframes": {
                interval: {"status": "validated", "candle_count": 200}
                for interval in ("15m", "1h", "4h", "1d")
            },
        },
    }


def _final_report(signal="BUY", signal_eligible=False):
    direction = "bullish" if signal == "BUY" else "bearish"
    return {
        "signal": signal,
        "research_status": "conditional_scenario",
        "fresh_candle_refetch_complete": True,
        "current_market": {"live_verified": True},
        "execution_enabled": False,
        "is_trading_signal": False,
        "scenarios": {direction: {"entry_trigger": 1.0}},
        "data_quality": {"reasons": []},
        "signal_eligible": signal_eligible,
    }


def test_first_pass_reports_only_measured_stages_and_nulls_unmeasured_stages():
    coverage = build_scan_coverage(_scan(), requested_limit=10_000, min_quote_volume=1_000_000)
    stages = coverage["coverage"]
    assert [stages[f"{i}_{name}"]["count"] for i, name in enumerate((
        "discovered_market_rows", "valid_market_rows", "active_spot_quote_markets",
        "eligible_pairs_discovered", "pairs_included_in_scan",
    ), start=1)] == [150, 140, 100, 80, 60]
    for key in ("6_complete_candles", "7_successfully_analyzed",
                "8_passed_final_verification", "9_eligible_research_setups"):
        assert stages[key]["count"] is None
        assert stages[key]["measured_at"] is None
    assert coverage["state"] == "scan_only_not_persisted"
    assert coverage["completed_at"] == "2026-12-26T00:00:03+00:00"
    assert coverage["duration_ms"] == 3000
    assert coverage["signals"]["BUY"] is None
    assert coverage["request_budget"]["weight_used"] is None


def test_full_scan_reports_monotonic_measured_funnel_and_aggregate_decision():
    results = [
        {**_complete_candidate("BTCUSDT"), "final_verification": _final_report("BUY")},
        _complete_candidate("ETHUSDT", "hold_no_alignment"),
    ]
    coverage = build_scan_coverage(
        _scan(),
        deep={"started_at": "2026-12-26T00:00:03+00:00", "finished_at": "2026-12-26T00:00:08+00:00", "results": results},
        decision={"signal": "BUY"},
        requested_limit=10_000,
        completed_at="2026-12-26T00:00:09+00:00",
    )
    counts = [item["count"] for item in coverage["coverage"].values()]
    assert counts == [150, 140, 100, 80, 60, 2, 2, 1, 0]
    assert coverage["signals"] == {
        "BUY": 1, "SELL": 0, "HOLD": 0, "NO_TRADE": 0, "INSUFFICIENT_DATA": 0,
    }
    assert coverage["decision_denominator"] == 1
    assert "not one decision per analyzed asset" in coverage["decision_scope"]
    assert coverage["duration_ms"] == 9000
    assert coverage["state"] == "synchronous_not_persisted"


def test_eligible_research_setup_requires_actual_eligibility_gate():
    candidate = {**_complete_candidate("BTCUSDT"), "final_verification": _final_report("BUY", True)}
    coverage = build_scan_coverage(
        _scan(), deep={"finished_at": "2026-12-26T00:00:08+00:00", "results": [candidate]},
        decision={"signal": "BUY"}, completed_at="2026-12-26T00:00:09+00:00",
    )
    assert coverage["coverage"]["8_passed_final_verification"]["count"] == 1
    assert coverage["coverage"]["9_eligible_research_setups"]["count"] == 1


def test_non_monotonic_stage_counts_fail_closed():
    scan = _scan()
    scan["binance_pair_universe"]["market_rows_received"] = 100
    import pytest
    with pytest.raises(ValueError, match="not monotonic"):
        build_scan_coverage(scan)


def test_boolean_and_invalid_stage_counts_are_unknown_not_zero():
    scan = _scan()
    scan["binance_pair_universe"]["market_rows_received"] = True
    scan["binance_pair_universe"]["valid_market_rows"] = 90
    scan["binance_pair_universe"]["active_spot_quote_markets"] = 80
    scan["binance_pair_universe"]["eligible_pairs_discovered"] = 70
    scan["binance_pair_universe"]["pairs_returned"] = 60
    coverage = build_scan_coverage(scan)
    assert coverage["coverage"]["1_discovered_market_rows"]["count"] is None
