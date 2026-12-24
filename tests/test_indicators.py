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
