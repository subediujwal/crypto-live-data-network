from datetime import datetime, timezone
from app.analysis.futures_candle_quality import validate_futures_candle_section

STEP=900_000
def candles(count=35):
    start=1_800_000_000_000//STEP*STEP
    return [{"open_time_ms":start+i*STEP,"close_time_ms":start+(i+1)*STEP-1,
             "open":"100","high":"105","low":"99","close":"103","volume":"12"} for i in range(count)]
def section(rows=None):
    rows=rows if rows is not None else candles(); latest=rows[-1]["close_time_ms"]
    return {"status":"available","source":"Binance USD-M Futures",
            "source_timestamp":datetime.fromtimestamp(latest/1000,timezone.utc).isoformat(),
            "received_at":datetime.fromtimestamp((latest+1000)/1000,timezone.utc).isoformat(),
            "finality_reference":"binance_server_time","freshness":{"status":"fresh"},"data":rows}

def test_valid_contiguous_series_passes():
    r=validate_futures_candle_section(section(),"15m"); assert r["status"]=="valid" and r["bars"]==35
def test_short_history_is_insufficient():
    r=validate_futures_candle_section(section(candles(7)),"15m",min_candles=20)
    assert r["status"]=="insufficient_data" and "insufficient_sample" in r["reasons"]
def test_gap_is_detected_not_filled():
    rows=candles(); rows[12]["open_time_ms"]+=STEP; rows[12]["close_time_ms"]+=STEP
    r=validate_futures_candle_section(section(rows),"15m")
    assert r["status"]=="invalid" and r["gap_count"]==1
def test_duplicate_and_out_of_order_are_rejected():
    rows=candles(); rows[10]=dict(rows[9]); r=validate_futures_candle_section(section(rows),"15m")
    assert r["duplicate_count"]==1 and r["out_of_order_count"]==1 and r["status"]=="invalid"
def test_invalid_ohlcv_and_boolean_are_rejected():
    rows=candles(); rows[4]["volume"]=True; rows[5]["high"]="98"
    r=validate_futures_candle_section(section(rows),"15m")
    assert r["invalid_ohlcv_count"]==2 and r["status"]=="invalid"
def test_missing_finality_or_freshness_fails_closed():
    d=section(); d["finality_reference"]=None; d["freshness"]={"status":"stale"}
    r=validate_futures_candle_section(d,"15m")
    assert "exchange_server_time_finality_missing" in r["reasons"] and "source_freshness_not_verified" in r["reasons"]
def test_source_timestamp_must_match_last_close():
    d=section(); d["source_timestamp"]=datetime.now(timezone.utc).isoformat()
    assert "source_timestamp_mismatch" in validate_futures_candle_section(d,"15m")["reasons"]
def test_interval_close_boundary_is_checked():
    rows=candles(); rows[3]["close_time_ms"]+=1
    assert validate_futures_candle_section(section(rows),"15m")["invalid_ohlcv_count"]==1
def test_stale_latest_close_is_rejected():
    d=section(); latest=d["data"][-1]["close_time_ms"]
    r=validate_futures_candle_section(d,"15m",now_ms=latest+STEP*3)
    assert "latest_candle_stale_or_future" in r["reasons"]
def test_invalid_arguments_raise():
    d=section()
    for interval,kw in [("1d",{}),("15m",{"min_candles":True}),("15m",{"now_ms":False})]:
        try: validate_futures_candle_section(d,interval,**kw)
        except ValueError: pass
        else: raise AssertionError("Expected ValueError")
