"""Deterministic indicators for quality-validated USD-M Futures candles."""
from __future__ import annotations
import math
from typing import Any

def _finite(value: Any) -> float | None:
    if value is None or isinstance(value, bool): return None
    try: number=float(value)
    except (TypeError,ValueError,OverflowError): return None
    return number if math.isfinite(number) else None

def _series(candles: list[dict], key: str) -> list[float]:
    values=[]
    for row in candles:
        if not isinstance(row,dict): raise ValueError("candle rows must be objects")
        value=_finite(row.get(key))
        if value is None: raise ValueError(f"candle {key} values must be finite numbers")
        values.append(value)
    return values

def _ema(values: list[float], period: int) -> list[float | None]:
    output=[None]*len(values)
    if len(values)<period: return output
    current=sum(values[:period])/period; output[period-1]=current
    alpha=2.0/(period+1)
    for i in range(period,len(values)):
        current=alpha*values[i]+(1-alpha)*current; output[i]=current
    return output

def _rsi_wilder(closes: list[float], period: int=14) -> list[float | None]:
    output=[None]*len(closes)
    if len(closes)<=period: return output
    changes=[closes[i]-closes[i-1] for i in range(1,len(closes))]
    gains=[max(x,0.0) for x in changes]; losses=[max(-x,0.0) for x in changes]
    avg_gain=sum(gains[:period])/period; avg_loss=sum(losses[:period])/period
    def value(gain,loss):
        if loss==0: return 100.0 if gain>0 else 50.0
        if gain==0: return 0.0
        return 100.0-100.0/(1.0+gain/loss)
    output[period]=value(avg_gain,avg_loss)
    for i in range(period,len(changes)):
        avg_gain=(avg_gain*(period-1)+gains[i])/period
        avg_loss=(avg_loss*(period-1)+losses[i])/period
        output[i+1]=value(avg_gain,avg_loss)
    return output

def _atr_wilder(candles: list[dict], period: int=14) -> list[float | None]:
    output=[None]*len(candles)
    if len(candles)<period: return output
    highs=_series(candles,"high"); lows=_series(candles,"low"); closes=_series(candles,"close")
    tr=[]
    for i,(high,low) in enumerate(zip(highs,lows)):
        tr.append(high-low if i==0 else max(high-low,abs(high-closes[i-1]),abs(low-closes[i-1])))
    current=sum(tr[:period])/period; output[period-1]=current
    for i in range(period,len(tr)):
        current=(current*(period-1)+tr[i])/period; output[i]=current
    return output

def _latest(values):
    return {"value":values[-1] if values else None,"previous":values[-2] if len(values)>1 else None}

def _relative_strength(candles,btc_candles,lookback):
    if len(candles)<=lookback or len(btc_candles)<=lookback:
        return {"status":"insufficient_data","lookback_bars":lookback}
    symbol_times=[r.get("open_time_ms") for r in candles]
    btc_times=[r.get("open_time_ms") for r in btc_candles]
    if symbol_times[-lookback-1:]!=btc_times[-lookback-1:]:
        return {"status":"unaligned","lookback_bars":lookback}
    sn=_finite(candles[-1].get("close")); so=_finite(candles[-lookback-1].get("close"))
    bn=_finite(btc_candles[-1].get("close")); bo=_finite(btc_candles[-lookback-1].get("close"))
    if None in (sn,so,bn,bo) or min(so,bo)<=0:
        return {"status":"invalid_data","lookback_bars":lookback}
    sr=(sn/so-1)*100; br=(bn/bo-1)*100
    return {"status":"available","lookback_bars":lookback,"symbol_return_pct":sr,
            "btc_return_pct":br,"relative_return_pct_points":sr-br}

def compute_futures_indicators(candles: list[dict],quality_report: dict,*,btc_candles=None,btc_quality_report=None,relative_lookback: int=20) -> dict:
    """Calculate EMA12/26, RSI14, MACD12/26/9, ATR14 and relative volume."""
    if not isinstance(quality_report,dict) or quality_report.get("status")!="valid":
        return {"status":"rejected_quality","reason":"A valid candle-quality report is required before indicators.",
                "quality_status":quality_report.get("status") if isinstance(quality_report,dict) else None}
    if not isinstance(candles,list) or any(not isinstance(r,dict) for r in candles):
        raise ValueError("candles must be a list of candle objects")
    if isinstance(relative_lookback,bool) or not isinstance(relative_lookback,int) or relative_lookback<1:
        raise ValueError("relative_lookback must be a positive integer")
    if len(candles)<35:
        return {"status":"insufficient_data","bars":len(candles),"required_bars":35,
                "reason":"At least 35 contiguous validated candles are required for EMA, MACD signal and supporting indicators."}
    closes=_series(candles,"close"); volumes=_series(candles,"volume")
    if any(x<=0 for x in closes) or any(x<0 for x in volumes):
        raise ValueError("close prices must be positive and volumes non-negative")
    e12=_ema(closes,12); e26=_ema(closes,26)
    macd=[a-b if a is not None and b is not None else None for a,b in zip(e12,e26)]
    valid_macd=[x for x in macd if x is not None]
    signal_valid=_ema(valid_macd,9); signal=[None]*len(candles)
    start=len(candles)-len(valid_macd)
    for offset,value in enumerate(signal_valid): signal[start+offset]=value
    hist=[a-b if a is not None and b is not None else None for a,b in zip(macd,signal)]
    rsi=_rsi_wilder(closes,14); atr=_atr_wilder(candles,14)
    baseline=sum(volumes[-21:-1])/20 if len(volumes)>=21 else None
    relative_volume=volumes[-1]/baseline if baseline is not None and baseline>0 else None
    return {
      "status":"available","bars":len(candles),
      "parameters":{"ema":[12,26],"rsi":14,"macd":[12,26,9],"atr":14,
                    "relative_volume_baseline_bars":20,"relative_volume_excludes_current_bar":True},
      "ema_12":_latest(e12),"ema_26":_latest(e26),"rsi_14":_latest(rsi),
      "macd":{"line":_latest(macd),"signal":_latest(signal),"histogram":_latest(hist)},
      "atr_14":_latest(atr),
      "relative_volume":{"value":relative_volume,"baseline_mean_volume":baseline,"current_volume":volumes[-1]},
      "btc_relative_strength": ({"status":"rejected_quality","reason":"BTC candles also require a valid candle-quality report."} if btc_candles is not None and (not isinstance(btc_quality_report,dict) or btc_quality_report.get("status")!="valid") else _relative_strength(candles,btc_candles,relative_lookback)) if btc_candles is not None else {"status":"not_requested","lookback_bars":relative_lookback},
      "signal":None,"trading_enabled":False
    }
