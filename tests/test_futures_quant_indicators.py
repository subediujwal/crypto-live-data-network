import math
import pytest
from app.analysis.futures_quant_indicators import compute_futures_indicators, _ema, _rsi_wilder, _atr_wilder

def series(values,start=1_800_000_000_000,step=900_000):
    return [{"open_time_ms":start+i*step,"close_time_ms":start+(i+1)*step-1,
             "open":v-0.5,"high":v+1.0,"low":v-1.0,"close":v,"volume":100+i}
            for i,v in enumerate(values)]
def quality(): return {"status":"valid"}

def test_ema_sma_seed_and_alpha():
    r=_ema([1.,2.,3.,4.],3); assert r[:2]==[None,None] and r[2]==2.0 and r[3]==3.0
def test_rsi_wilder_gain_and_loss_edges():
    assert _rsi_wilder([float(i) for i in range(20)],14)[-1]==100.0
    assert _rsi_wilder([float(20-i) for i in range(20)],14)[-1]==0.0
def test_atr_wilder_seed():
    r=_atr_wilder(series([100.]*20),14); assert r[13]==2.0 and r[-1]==2.0
def test_quality_gate_blocks_indicator_calculation():
    r=compute_futures_indicators(series([100.+i for i in range(40)]),{"status":"invalid"})
    assert r["status"]=="rejected_quality"
def test_short_history_is_explicit():
    r=compute_futures_indicators(series([100.+i for i in range(34)]),quality())
    assert r["status"]=="insufficient_data" and r["required_bars"]==35
def test_primary_indicators_returned_without_signal():
    rows=series([100.+i*.2+math.sin(i/3) for i in range(60)])
    r=compute_futures_indicators(rows,quality())
    assert r["status"]=="available"
    for key in ("ema_12","ema_26","rsi_14","atr_14"): assert r[key]["value"] is not None
    assert r["macd"]["signal"]["value"] is not None and r["macd"]["histogram"]["value"] is not None
    assert r["relative_volume"]["value"] is not None and r["signal"] is None
def test_relative_volume_excludes_current_candle():
    rows=series([100.+i for i in range(40)]); rows[-1]["volume"]=300
    r=compute_futures_indicators(rows,quality())
    assert r["relative_volume"]["baseline_mean_volume"]==128.5
    assert r["relative_volume"]["value"]==300/128.5
def test_btc_relative_strength_uses_aligned_returns():
    a=series([100.+i for i in range(45)]); b=series([100.+i*.5 for i in range(45)])
    r=compute_futures_indicators(a,quality(),btc_candles=b,btc_quality_report=quality(),relative_lookback=20)
    assert r["btc_relative_strength"]["status"]=="available"
    assert r["btc_relative_strength"]["relative_return_pct_points"]>0
def test_btc_relative_strength_rejects_misaligned_timestamps():
    a=series([100.+i for i in range(45)]); b=series([100.+i for i in range(45)],start=1_800_000_000_001)
    r=compute_futures_indicators(a,quality(),btc_candles=b,btc_quality_report=quality())
    assert r["btc_relative_strength"]["status"]=="unaligned"
def test_zero_volume_baseline_returns_null():
    rows=series([100.+i for i in range(40)])
    for row in rows[-21:]: row["volume"]=0
    assert compute_futures_indicators(rows,quality())["relative_volume"]["value"] is None
def test_nonfinite_close_rejected():
    rows=series([100.+i for i in range(40)]); rows[-1]["close"]=float("nan")
    with pytest.raises(ValueError): compute_futures_indicators(rows,quality())
def test_boolean_lookback_rejected():
    with pytest.raises(ValueError):
        compute_futures_indicators(series([100.+i for i in range(40)]),quality(),relative_lookback=True)

def test_btc_relative_strength_requires_its_own_quality_report():
    a=series([100.+i for i in range(45)]); b=series([100.+i for i in range(45)])
    r=compute_futures_indicators(a,quality(),btc_candles=b)
    assert r["btc_relative_strength"]["status"]=="rejected_quality"
