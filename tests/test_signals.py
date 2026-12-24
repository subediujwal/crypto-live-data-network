from app.analysis.signals import (
    build_research_signal,
    evaluate_research_signal,
    summarize_signal_performance,
)


def _report(direction="bullish", confidence=80, status="conditional_scenarios"):
    scenario = {
        "entry_reference_range": {"low": 104, "high": 106, "trigger": 105},
        "invalidation_level": 95,
        "targets": [120, 135],
        "risk_reward": {"target_1": 1.5, "target_2": 3.0},
        "confidence": {"score": confidence, "label": "high"},
    }
    return {
        "symbol": "BTCUSDT",
        "generated_at": "2026-12-24T00:00:00+00:00",
        "research_status": status,
        "research_bias": direction+"_research_bias" if direction in ("bullish","bearish") else "neutral_research_bias",
        "data_quality": {"status": "verified"},
        "scenarios": {"bullish": scenario if direction == "bullish" else None,
                      "bearish": scenario if direction == "bearish" else None},
        "current_market": {"price": 100, "quote_currency": "USDT", "live_verified": True},
        "timeframes": [{"timeframe":"4h","trend":direction}],
        "no_opportunity_reasons": [],
    }


def _candle(high, low, time="2026-12-24T01:00:00+00:00", close=110):
    return {"high":str(high),"low":str(low),"close":str(close),"is_closed":True,"close_time":time}


def test_build_research_signal_creates_four_hour_bullish_record():
    signal = build_research_signal(_report(), generated_at="2026-12-24T00:00:00+00:00")
    assert signal["direction"] == "bullish"
    assert signal["status"] == "active"
    assert signal["expires_at"] == "2026-12-24T04:00:00+00:00"
    assert signal["confidence_score"] == 80
    assert signal["entry_reference_range"]["trigger"] == 105
    assert signal["is_trading_signal"] is False
    assert signal["execution_enabled"] is False


def test_build_research_signal_returns_neutral_or_no_opportunity_when_thresholds_fail():
    neutral = build_research_signal(_report(direction="neutral"), generated_at="2026-12-24T00:00:00+00:00")
    low_confidence = build_research_signal(_report(confidence=40), generated_at="2026-12-24T00:00:00+00:00")
    unavailable = build_research_signal(_report(status="no_opportunity"), generated_at="2026-12-24T00:00:00+00:00")
    assert neutral["direction"] == "neutral"
    assert low_confidence["direction"] == "neutral"
    assert unavailable["direction"] == "no_opportunity"
    assert neutral["outcome"]["status"] == "neutral"
    assert low_confidence["outcome"]["status"] == "neutral"
    assert unavailable["outcome"]["status"] == "no_opportunity"


def test_evaluate_signal_records_target_hit_and_r_multiple():
    signal = build_research_signal(_report(), generated_at="2026-12-24T00:00:00+00:00")
    evaluated = evaluate_research_signal(
        signal,
        [
            _candle(110, 104, "2026-12-24T01:00:00+00:00", close=106),
            _candle(121, 106, "2026-12-24T02:00:00+00:00", close=120),
        ],
        evaluated_at="2026-12-24T03:00:00+00:00",
    )
    assert evaluated["outcome"]["status"] == "target_1_hit"
    assert evaluated["outcome"]["r_multiple"] == 1.5


def test_evaluate_signal_marks_same_candle_stop_and_target_as_ambiguous():
    signal = build_research_signal(_report(), generated_at="2026-12-24T00:00:00+00:00")
    evaluated = evaluate_research_signal(
        signal,
        [
            _candle(110, 104, "2026-12-24T01:00:00+00:00", close=106),
            _candle(121, 94, "2026-12-24T02:00:00+00:00", close=110),
        ],
        evaluated_at="2026-12-24T03:00:00+00:00",
    )
    assert evaluated["outcome"]["status"] == "ambiguous_intrabar"
    assert evaluated["outcome"]["r_multiple"] is None


def test_evaluate_signal_expires_without_forcing_an_outcome():
    signal = build_research_signal(_report(), generated_at="2026-12-24T00:00:00+00:00")
    evaluated = evaluate_research_signal(
        signal, [_candle(110, 100)], evaluated_at="2026-12-24T05:00:00+00:00"
    )
    assert evaluated["outcome"]["status"] == "expired_unresolved"
    assert evaluated["outcome"]["r_multiple"] is None


def test_performance_summary_excludes_ambiguous_and_unresolved_records():
    signals = [
        {"outcome":{"status":"target_1_hit","r_multiple":1.5}},
        {"outcome":{"status":"invalidated","r_multiple":-1.0}},
        {"outcome":{"status":"ambiguous_intrabar","r_multiple":None}},
        {"outcome":{"status":"expired_unresolved","r_multiple":None}},
    ]
    summary = summarize_signal_performance(signals)
    assert summary["decisive_outcomes"] == 2
    assert summary["win_rate_pct"] == 50.0
    assert summary["average_r_multiple"] == 0.25
    assert summary["ambiguous_excluded_from_win_rate"] == 1
    assert summary["unresolved_excluded_from_win_rate"] == 1
    assert summary["is_backtested_probability"] is False


def test_evaluator_does_not_stop_out_before_entry_trigger():
    signal = build_research_signal(_report(), generated_at="2026-12-24T00:00:00+00:00")
    evaluated = evaluate_research_signal(
        signal, [_candle(106, 94, close=100)], evaluated_at="2026-12-24T05:00:00+00:00"
    )
    assert evaluated["outcome"]["status"] == "expired_untriggered"
    assert evaluated["outcome"]["r_multiple"] is None


def test_evaluator_does_not_count_pre_activation_wick_as_stop():
    signal = build_research_signal(_report(), generated_at="2026-12-24T00:00:00+00:00")
    evaluated = evaluate_research_signal(
        signal, [_candle(106, 94, close=106)], evaluated_at="2026-12-24T02:00:00+00:00"
    )
    assert evaluated["outcome"]["status"] == "pending"
    assert evaluated["outcome"]["r_multiple"] is None


def test_evaluator_calculates_r_multiple_from_actual_signal_levels():
    report = _report()
    report["scenarios"]["bullish"]["targets"] = [125, 135]
    signal = build_research_signal(report, generated_at="2026-12-24T00:00:00+00:00")
    evaluated = evaluate_research_signal(
        signal,
        [
            _candle(110, 104, "2026-12-24T01:00:00+00:00", close=106),
            _candle(126, 106, "2026-12-24T02:00:00+00:00", close=124),
        ],
        evaluated_at="2026-12-24T03:00:00+00:00",
    )
    assert evaluated["outcome"]["status"] == "target_1_hit"
    assert evaluated["outcome"]["r_multiple"] == 2.0


def test_evaluator_requires_timezone_aware_candle_times():
    signal = build_research_signal(_report(), generated_at="2026-12-24T00:00:00+00:00")
    naive = {"high": "121", "low": "104", "is_closed": True, "close_time": "2026-12-24T02:00:00"}
    evaluated = evaluate_research_signal(
        signal, [naive], evaluated_at="2026-12-24T05:00:00+00:00"
    )
    assert evaluated["outcome"]["status"] == "expired_untriggered"


def test_bearish_signal_requires_downside_entry_activation():
    report = _report(direction="bearish")
    report["scenarios"]["bearish"].update({
        "entry_reference_range": {"low": 94, "high": 96, "trigger": 95},
        "invalidation_level": 105,
        "targets": [80, 65],
    })
    signal = build_research_signal(report, generated_at="2026-12-24T00:00:00+00:00")
    evaluated = evaluate_research_signal(
        signal,
        [
            _candle(96, 90, "2026-12-24T01:00:00+00:00", close=94),
            _candle(106, 75, "2026-12-24T02:00:00+00:00", close=90),
        ],
        evaluated_at="2026-12-24T03:00:00+00:00",
    )
    assert evaluated["outcome"]["status"] == "ambiguous_intrabar"


def test_performance_summary_counts_untriggered_and_awaiting_entry_as_unresolved():
    summary = summarize_signal_performance([
        {"outcome": {"status": "awaiting_entry", "r_multiple": None}},
        {"outcome": {"status": "expired_untriggered", "r_multiple": None}},
        {"outcome": {"status": "no_opportunity", "r_multiple": None}},
    ])
    assert summary["decisive_outcomes"] == 0
    assert summary["unresolved_excluded_from_win_rate"] == 2
    assert summary["outcome_counts"]["no_opportunity"] == 1


def test_evaluator_does_not_activate_on_a_wick_without_close_confirmation():
    signal = build_research_signal(_report(), generated_at="2026-12-24T00:00:00+00:00")
    evaluated = evaluate_research_signal(
        signal, [_candle(110, 100, close=104)],
        evaluated_at="2026-12-24T05:00:00+00:00",
    )
    assert evaluated["outcome"]["status"] == "expired_untriggered"
