import pytest
from app.analysis.indicators import sma, ema, rsi, macd, bollinger, atr, vwap, analyze_candles


def test_sma_and_ema_known_values():
    assert sma([1,2,3,4,5],3) == [2.0,3.0,4.0]
    assert ema([1,2,3,4,5],3) == [2.0,3.0,4.0]


def test_rsi_flat_and_rising_series():
    assert rsi([5]*16,14)[-1] == 50.0
    assert rsi(list(range(16)),14)[-1] == 100.0


def test_macd_and_bollinger_have_consistent_outputs():
    values=list(range(1,41))
    result=macd(values)
    assert len(result["macd"]) == len(result["signal"]) == len(result["histogram"])
    bands=bollinger(values,20)
    assert bands["lower"][-1] < bands["middle"][-1] < bands["upper"][-1]


def test_atr_and_vwap():
    assert atr([11,12,13],[9,10,11],[10,11,12],2)[-1] == pytest.approx(2.0)
    assert vwap([3,4],[1,2],[2,3],[10,10]) == pytest.approx(2.5)


def test_analysis_requires_minimum_candle_history():
    with pytest.raises(ValueError):
        analyze_candles([{"close":"1","high":"1","low":"1","volume":"1"}]*10)

def test_analysis_includes_support_resistance_volatility_and_breakout():
    candles=[]
    for i in range(60):
        close=100 + (i % 8) * 0.5 + i * 0.1
        candles.append({"open":str(close-0.2),"high":str(close+0.4),"low":str(close-0.4),
                        "close":str(close),"volume":"5"})
    result=analyze_candles(candles)
    assert len(result["support_levels"]) >= 1
    assert len(result["resistance_levels"]) >= 1
    assert result["realized_volatility_pct_per_candle"] >= 0
    assert "5_candles" in result["momentum_pct"]
    assert result["breakout"] in {"bullish","bearish","none"}


def test_analysis_excludes_unfinished_candles_from_every_indicator():
    candles=[]
    for i in range(60):
        close=100+i
        candles.append({"open":str(close-0.5),"high":str(close+1),"low":str(close-1),
                        "close":str(close),"volume":"10","is_closed":True})
    # A dramatic in-progress candle must not alter sample size, latest close,
    # trend, RSI, or any other calculation.
    candles.append({"open":"160","high":"1000","low":"1","close":"900","volume":"9999","is_closed":False})
    result=analyze_candles(candles)
    assert result["sample_size"] == 60
    assert result["latest_close"] == 159.0
    assert result["rsi_14"] == 100.0
    assert result["trend"] == "bullish"


def test_analysis_requires_30_completed_candles_after_filtering():
    candles=[{"open":"1","high":"2","low":"1","close":"1.5","volume":"1","is_closed":True} for _ in range(29)]
    candles.append({"open":"1","high":"100","low":"0.1","close":"99","volume":"1000","is_closed":False})
    with pytest.raises(ValueError, match="30 completed candles"):
        analyze_candles(candles)


def test_analysis_returns_long_period_moving_averages_and_volume_metrics():
    candles=[]
    for i in range(250):
        close=100+i
        candles.append({"open":str(close-0.5),"high":str(close+1),"low":str(close-1),
                        "close":str(close),"volume":str(10+i%5),"is_closed":True})
    result=analyze_candles(candles)
    assert result["ema_9"] is not None
    assert result["ema_20"] is not None
    assert result["ema_50"] is not None
    assert result["ema_200"] is not None
    assert result["sma_20"] == sum(range(330,350))/20
    assert result["sma_50"] == sum(range(300,350))/50
    assert result["sma_200"] == sum(range(150,350))/200
    assert result["volume_20_avg"] > 0
    assert result["volume_ratio_20"] > 0


def test_long_period_moving_averages_remain_null_without_200_completed_candles():
    candles=[{"open":"1","high":"2","low":"0.5","close":str(i+1),"volume":"10","is_closed":True} for i in range(100)]
    result=analyze_candles(candles)
    assert result["ema_200"] is None
    assert result["sma_200"] is None
