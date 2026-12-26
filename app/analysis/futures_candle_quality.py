"""Fail-closed quality validation for Binance USD-M Futures candle sections."""
from __future__ import annotations
from datetime import datetime
import math
from typing import Any

INTERVAL_MS = {"15m": 900_000, "1h": 3_600_000, "4h": 14_400_000}

def _number(value: Any) -> float | None:
    if value is None or isinstance(value, bool): return None
    try: parsed = float(value)
    except (TypeError, ValueError, OverflowError): return None
    return parsed if math.isfinite(parsed) else None

def _timestamp_ms(value: Any) -> int | None:
    if isinstance(value, bool): return None
    try: parsed = int(value)
    except (TypeError, ValueError, OverflowError): return None
    return parsed if parsed > 0 else None

def validate_futures_candle_section(section: dict, interval: str, *, min_candles: int = 30,
                                    now_ms: int | None = None, max_clock_skew_ms: int = 5_000) -> dict:
    """Validate provenance, finality, freshness, OHLCV, alignment and continuity.
    Does not sort, repair, fill, interpolate, or mutate input observations.
    """
    if interval not in INTERVAL_MS: raise ValueError("interval must be one of 15m, 1h, or 4h")
    if isinstance(min_candles, bool) or not isinstance(min_candles, int) or min_candles < 2:
        raise ValueError("min_candles must be an integer >= 2")
    if isinstance(max_clock_skew_ms, bool) or not isinstance(max_clock_skew_ms, int) or max_clock_skew_ms < 0:
        raise ValueError("max_clock_skew_ms must be a non-negative integer")
    if now_ms is not None and (isinstance(now_ms, bool) or not isinstance(now_ms, int) or now_ms <= 0):
        raise ValueError("now_ms must be a positive integer")
    result = {"status":"unavailable","interval":interval,"bars":0,"required_bars":min_candles,
              "gap_count":0,"duplicate_count":0,"out_of_order_count":0,"invalid_ohlcv_count":0,
              "reasons":[],"source":section.get("source") if isinstance(section,dict) else None,
              "source_timestamp":section.get("source_timestamp") if isinstance(section,dict) else None,
              "received_at":section.get("received_at") if isinstance(section,dict) else None,
              "finality_reference":section.get("finality_reference") if isinstance(section,dict) else None}
    if not isinstance(section,dict):
        result["reasons"].append("section_not_object"); return result
    if section.get("status") != "available": result["reasons"].append("source_section_not_available")
    if section.get("finality_reference") != "binance_server_time":
        result["reasons"].append("exchange_server_time_finality_missing")
    freshness=section.get("freshness")
    if not isinstance(freshness,dict) or freshness.get("status") != "fresh":
        result["reasons"].append("source_freshness_not_verified")
    candles=section.get("data")
    if not isinstance(candles,list):
        result["reasons"].append("candle_data_not_list"); return result
    result["bars"]=len(candles); step=INTERVAL_MS[interval]
    previous=None; seen=set(); valid=0
    for row in candles:
        if not isinstance(row,dict):
            result["invalid_ohlcv_count"]+=1; continue
        opened=_timestamp_ms(row.get("open_time_ms")); closed=_timestamp_ms(row.get("close_time_ms"))
        vals=[_number(row.get(k)) for k in ("open","high","low","close","volume")]
        if opened is None or closed is None or any(v is None for v in vals):
            result["invalid_ohlcv_count"]+=1; continue
        op,hi,lo,cl,vol=vals
        if min(op,hi,lo,cl)<=0 or vol<0 or hi<max(op,cl,lo) or lo>min(op,cl,hi) or closed!=opened+step-1 or opened%step:
            result["invalid_ohlcv_count"]+=1; continue
        if opened in seen: result["duplicate_count"]+=1
        if previous is not None:
            if opened<previous: result["out_of_order_count"]+=1
            elif opened>previous+step: result["gap_count"]+=max(1,(opened-previous)//step-1)
        seen.add(opened); previous=opened; valid+=1
    if valid != len(candles): result["reasons"].append("invalid_ohlcv_or_timestamps")
    if result["duplicate_count"]: result["reasons"].append("duplicate_candles")
    if result["out_of_order_count"]: result["reasons"].append("out_of_order_candles")
    if result["gap_count"]: result["reasons"].append("candle_gaps")
    if len(candles)<min_candles: result["reasons"].append("insufficient_sample")
    if candles and isinstance(candles[-1],dict):
        last=_timestamp_ms(candles[-1].get("close_time_ms"))
        try:
            parsed=datetime.fromisoformat(section.get("source_timestamp").replace("Z","+00:00"))
            source_ms=int(parsed.timestamp()*1000)
        except (AttributeError,TypeError,ValueError,OverflowError): source_ms=None
        if last is None or source_ms is None or source_ms!=last:
            result["reasons"].append("source_timestamp_mismatch")
        try:
            received=datetime.fromisoformat(section.get("received_at").replace("Z","+00:00"))
            received_ms=int(received.timestamp()*1000)
        except (AttributeError,TypeError,ValueError,OverflowError): received_ms=None
        if received_ms is None or last is None: result["reasons"].append("receipt_timestamp_invalid")
        else:
            age=(now_ms if now_ms is not None else received_ms)-last
            if age < -max_clock_skew_ms or age > step*2: result["reasons"].append("latest_candle_stale_or_future")
            result["latest_candle_age_ms"]=age
    result["valid_bars"]=valid
    result["status"]="valid" if not result["reasons"] else ("insufficient_data" if result["reasons"]==["insufficient_sample"] else "invalid")
    return result
