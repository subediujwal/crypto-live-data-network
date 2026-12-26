"""Transparent multi-timeframe research-candidate eligibility rules.

These provisional rules are deterministic filters, not a proven strategy.
They emit no orders, entry prices, stops, targets, leverage, or position sizing.
"""
from __future__ import annotations
import math

RULESET_VERSION="usdm-mtf-candidate-v2"
REQUIRED_TIMEFRAMES=("15m","1h","4h")
THRESHOLDS={
 "relative_volume_min":1.2,
 "long":{"rsi_15m":[50.0,75.0],"rsi_htf":[50.0,70.0]},
 "short":{"rsi_15m":[25.0,50.0],"rsi_htf":[30.0,50.0]},
}

def _num(value):
    if value is None or isinstance(value,bool): return None
    try: result=float(value)
    except (TypeError,ValueError,OverflowError): return None
    return result if math.isfinite(result) else None

def _value(indicators,key):
    section=indicators.get(key) if isinstance(indicators,dict) else None
    return _num(section.get("value")) if isinstance(section,dict) else None

def _snapshot(timeframes):
    result={}
    for tf in REQUIRED_TIMEFRAMES:
        block=timeframes[tf]; ind=block["indicators"]
        result[tf]={
          "ema12":_value(ind,"ema_12"),"ema26":_value(ind,"ema_26"),
          "rsi14":_value(ind,"rsi_14"),
          "macd_histogram":_value(ind.get("macd"),"histogram"),
          "relative_volume":_value(ind,"relative_volume"),
          "btc_relative_return_pct_points":_num(ind.get("btc_relative_strength",{}).get("relative_return_pct_points")) if isinstance(ind.get("btc_relative_strength"),dict) else None
        }
    return result

def evaluate_futures_research_signal(timeframes: dict, *, symbol: str | None = None, benchmark_symbol: str = "BTCUSDT") -> dict:
    """Return BUY/SELL only when all three timeframes pass explicit rules.

    When the evaluated symbol is the benchmark itself, relative strength versus
    that same symbol is mathematically zero and is not a directional filter.
    """
    normalized_symbol = str(symbol or "").strip().upper()
    normalized_benchmark = str(benchmark_symbol or "BTCUSDT").strip().upper()
    is_benchmark_self_comparison = bool(normalized_symbol and normalized_symbol == normalized_benchmark)
    base={"ruleset_version":RULESET_VERSION,"signal":"WAIT","signal_eligible":False,
          "status":"unavailable","reasons":[],"thresholds":THRESHOLDS,
          "trading_enabled":False,"orders_created":False}
    if not isinstance(timeframes,dict):
        base["reasons"]=["timeframes_must_be_object"]; return base
    missing=[tf for tf in REQUIRED_TIMEFRAMES if tf not in timeframes]
    if missing:
        base["reasons"]=["missing_timeframes:"+",".join(missing)]; return base
    for tf in REQUIRED_TIMEFRAMES:
        block=timeframes[tf]
        if not isinstance(block,dict) or not isinstance(block.get("quality_report"),dict) or block["quality_report"].get("status")!="valid":
            base["reasons"].append(tf+"_candle_quality_not_valid")
        elif not isinstance(block.get("indicators"),dict) or block["indicators"].get("status")!="available":
            base["reasons"].append(tf+"_indicators_not_available")
    if base["reasons"]:
        base["status"]="unavailable"; return base

    evidence=_snapshot(timeframes)
    required_fields=("ema12","ema26","rsi14","macd_histogram")
    for tf,values in evidence.items():
        if any(values[key] is None for key in required_fields):
            base["reasons"].append(tf+"_required_indicator_missing")
        if tf=="15m" and values["relative_volume"] is None:
            base["reasons"].append("15m_relative_volume_missing")
    for tf in ("1h","4h"):
        if evidence[tf]["btc_relative_return_pct_points"] is None:
            base["reasons"].append(tf+"_btc_relative_strength_missing")
    if base["reasons"]:
        base["status"]="unavailable"; return base

    def bullish_trend(tf):
        v=evidence[tf]
        return v["ema12"]>v["ema26"] and v["macd_histogram"]>0
    def bearish_trend(tf):
        v=evidence[tf]
        return v["ema12"]<v["ema26"] and v["macd_histogram"]<0

    long_ok=all(bullish_trend(tf) for tf in ("1h","4h"))
    long_ok=long_ok and all(THRESHOLDS["long"]["rsi_htf"][0] <= evidence[tf]["rsi14"] <= THRESHOLDS["long"]["rsi_htf"][1] for tf in ("1h","4h"))
    long_ok=long_ok and bullish_trend("15m")
    long_ok=long_ok and THRESHOLDS["long"]["rsi_15m"][0] <= evidence["15m"]["rsi14"] <= THRESHOLDS["long"]["rsi_15m"][1]
    long_ok=long_ok and evidence["15m"]["relative_volume"] >= THRESHOLDS["relative_volume_min"]
    long_ok=long_ok and (is_benchmark_self_comparison or all(evidence[tf]["btc_relative_return_pct_points"]>0 for tf in ("1h","4h")))

    short_ok=all(bearish_trend(tf) for tf in ("1h","4h"))
    short_ok=short_ok and all(THRESHOLDS["short"]["rsi_htf"][0] <= evidence[tf]["rsi14"] <= THRESHOLDS["short"]["rsi_htf"][1] for tf in ("1h","4h"))
    short_ok=short_ok and bearish_trend("15m")
    short_ok=short_ok and THRESHOLDS["short"]["rsi_15m"][0] <= evidence["15m"]["rsi14"] <= THRESHOLDS["short"]["rsi_15m"][1]
    short_ok=short_ok and evidence["15m"]["relative_volume"] >= THRESHOLDS["relative_volume_min"]
    short_ok=short_ok and (is_benchmark_self_comparison or all(evidence[tf]["btc_relative_return_pct_points"]<0 for tf in ("1h","4h")))

    base["evidence"]=evidence
    base["benchmark_comparison"] = {
        "symbol": normalized_symbol or None,
        "benchmark_symbol": normalized_benchmark,
        "is_self_comparison": is_benchmark_self_comparison,
        "relative_strength_filter_applied": not is_benchmark_self_comparison,
    }
    if is_benchmark_self_comparison:
        relative_strength_reason = "benchmark_self_comparison_skipped"
    else:
        relative_strength_reason = None
    if long_ok and not short_ok:
        reasons=["15m_1h_4h_bullish_alignment","momentum_confirmed","relative_volume_confirmed"]
        reasons.append(relative_strength_reason or "btc_relative_strength_positive")
        base.update({"signal":"BUY","signal_eligible":True,"status":"candidate","reasons":reasons})
    elif short_ok and not long_ok:
        reasons=["15m_1h_4h_bearish_alignment","momentum_confirmed","relative_volume_confirmed"]
        reasons.append(relative_strength_reason or "btc_relative_strength_negative")
        base.update({"signal":"SELL","signal_eligible":True,"status":"candidate","reasons":reasons})
    else:
        base["status"]="wait"
        base["reasons"]=["no_complete_directional_setup"]
        if long_ok and short_ok:
            base["reasons"]=["conflicting_directional_setups"]
    return base
