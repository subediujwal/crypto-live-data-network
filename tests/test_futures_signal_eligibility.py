from copy import deepcopy
from app.analysis.futures_signal_eligibility import evaluate_futures_research_signal, RULESET_VERSION

def block(direction="long",tf="1h"):
    long=direction=="long"
    return {"quality_report":{"status":"valid"},"indicators":{
      "status":"available",
      "ema_12":{"value":110 if long else 90},"ema_26":{"value":100 if long else 100},
      "rsi_14":{"value":60 if long else 40},
      "macd":{"histogram":{"value":2 if long else -2}},
      "relative_volume":{"value":1.8},
      "btc_relative_strength":{"status":"available","relative_return_pct_points":2 if long else -2}
    }}

def setup(direction="long"):
    return {"15m":block(direction),"1h":block(direction),"4h":block(direction)}

def test_bullish_three_timeframe_alignment_is_buy_candidate():
    r=evaluate_futures_research_signal(setup("long"))
    assert r["signal"]=="BUY" and r["signal_eligible"] is True and r["status"]=="candidate"
    assert r["ruleset_version"]==RULESET_VERSION and r["trading_enabled"] is False

def test_bearish_three_timeframe_alignment_is_sell_candidate():
    r=evaluate_futures_research_signal(setup("short"))
    assert r["signal"]=="SELL" and r["signal_eligible"] is True

def test_missing_timeframe_is_unavailable_not_wait():
    data=setup(); del data["4h"]
    r=evaluate_futures_research_signal(data)
    assert r["signal"]=="WAIT" and r["status"]=="unavailable"
    assert "missing_timeframes:4h" in r["reasons"]

def test_invalid_quality_blocks_candidate():
    data=setup(); data["1h"]["quality_report"]["status"]="invalid"
    assert evaluate_futures_research_signal(data)["status"]=="unavailable"

def test_missing_btc_relative_strength_blocks_candidate():
    data=setup(); data["4h"]["indicators"]["btc_relative_strength"]["relative_return_pct_points"]=None
    assert evaluate_futures_research_signal(data)["status"]=="unavailable"

def test_low_relative_volume_returns_wait():
    data=setup(); data["15m"]["indicators"]["relative_volume"]["value"]=1.19
    r=evaluate_futures_research_signal(data)
    assert r["signal"]=="WAIT" and r["status"]=="wait"

def test_conflicting_timeframe_trend_returns_wait():
    data=setup(); data["15m"]=block("short")
    r=evaluate_futures_research_signal(data)
    assert r["signal"]=="WAIT" and r["status"]=="wait"

def test_overbought_long_is_not_eligible():
    data=setup(); data["1h"]["indicators"]["rsi_14"]["value"]=72
    assert evaluate_futures_research_signal(data)["signal"]=="WAIT"

def test_oversold_short_is_not_eligible():
    data=setup("short"); data["4h"]["indicators"]["rsi_14"]["value"]=25
    assert evaluate_futures_research_signal(data)["signal"]=="WAIT"

def test_nonfinite_indicator_is_unavailable():
    data=setup(); data["15m"]["indicators"]["ema_12"]["value"]=float("nan")
    assert evaluate_futures_research_signal(data)["status"]=="unavailable"

def test_input_is_not_mutated():
    data=setup(); original=deepcopy(data)
    evaluate_futures_research_signal(data)
    assert data==original

def test_non_object_input_fails_closed():
    r=evaluate_futures_research_signal(None)
    assert r["signal"]=="WAIT" and r["status"]=="unavailable"

def test_malformed_nested_indicator_fails_closed():
    data=setup(); data["15m"]["indicators"]["macd"]=None
    r=evaluate_futures_research_signal(data)
    assert r["status"]=="unavailable"
    assert "15m_required_indicator_missing" in r["reasons"]


def test_btc_benchmark_can_receive_directional_candidate_without_self_outperformance():
    for direction, expected in (("long", "BUY"), ("short", "SELL")):
        data = setup(direction)
        for timeframe in ("1h", "4h"):
            data[timeframe]["indicators"]["btc_relative_strength"]["relative_return_pct_points"] = 0.0
        result = evaluate_futures_research_signal(data, symbol="BTCUSDT", benchmark_symbol="BTCUSDT")
        assert result["signal"] == expected
        assert result["signal_eligible"] is True
        assert result["benchmark_comparison"]["is_self_comparison"] is True
        assert result["benchmark_comparison"]["relative_strength_filter_applied"] is False
        assert "benchmark_self_comparison_skipped" in result["reasons"]


def test_altcoin_still_requires_positive_or_negative_btc_relative_strength():
    data = setup("long")
    for timeframe in ("1h", "4h"):
        data[timeframe]["indicators"]["btc_relative_strength"]["relative_return_pct_points"] = 0.0
    result = evaluate_futures_research_signal(data, symbol="ETHUSDT", benchmark_symbol="BTCUSDT")
    assert result["signal"] == "WAIT"
    assert result["benchmark_comparison"]["is_self_comparison"] is False
    assert result["benchmark_comparison"]["relative_strength_filter_applied"] is True
