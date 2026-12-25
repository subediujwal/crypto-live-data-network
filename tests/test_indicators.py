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


def test_analysis_excludes_still_forming_candle_when_finality_metadata_exists():
    candles=[]
    for i in range(35):
        close=100+i
        candles.append({
            "open":str(close-0.5),"high":str(close+1),"low":str(close-1),
            "close":str(close),"volume":"10","is_closed":i<34,
        })
    result=analyze_candles(candles)
    assert result["candle_count"] == 34
    assert result["completed_candles_only"] is True
    assert result["latest_close"] == 133

def test_analysis_rejects_fewer_than_thirty_four_completed_candles():
    candles=[]
    for i in range(34):
        close=100+i
        candles.append({
            "open":str(close-0.5),"high":str(close+1),"low":str(close-1),
            "close":str(close),"volume":"10","is_closed":i<33,
        })
    with pytest.raises(ValueError, match="34 completed candles"):
        analyze_candles(candles)


def _valid_ohlcv_candles():
    candles = []
    for index in range(60):
        close = 100 + index * 0.1
        candles.append({
            "open": str(close - 0.05), "high": str(close + 0.2),
            "low": str(close - 0.2), "close": str(close), "volume": "10",
        })
    return candles


def test_analysis_rejects_inconsistent_ohlc_bounds():
    candles = _valid_ohlcv_candles()
    candles[20]["high"] = str(float(candles[20]["close"]) - 1)
    with pytest.raises(ValueError, match="OHLC bounds are inconsistent"):
        analyze_candles(candles)


def test_analysis_rejects_negative_volume_and_boolean_or_null_inputs():
    candles = _valid_ohlcv_candles()
    candles[10]["volume"] = "-1"
    with pytest.raises(ValueError, match="volume must be non-negative"):
        analyze_candles(candles)

    candles = _valid_ohlcv_candles()
    candles[10]["open"] = True
    with pytest.raises(ValueError, match="finite numeric observations"):
        analyze_candles(candles)

    candles = _valid_ohlcv_candles()
    candles[10]["close"] = None
    with pytest.raises(ValueError, match="finite numeric observations"):
        analyze_candles(candles)


def test_analysis_rejects_missing_ohlcv_fields():
    candles = _valid_ohlcv_candles()
    del candles[10]["open"]
    with pytest.raises(ValueError, match="complete OHLCV fields"):
        analyze_candles(candles)


def test_analysis_rejects_non_mapping_rows_even_when_finality_metadata_is_present():
    candles = _valid_ohlcv_candles()
    for candle in candles:
        candle["is_closed"] = True
    candles[20] = None
    with pytest.raises(ValueError, match="Every candle must be a mapping"):
        analyze_candles(candles)


def test_analysis_rejects_mixed_or_non_boolean_finality_metadata():
    candles = _valid_ohlcv_candles()
    for candle in candles:
        candle["is_closed"] = True
    del candles[20]["is_closed"]
    with pytest.raises(ValueError, match="finality metadata must be present and boolean"):
        analyze_candles(candles)

    candles = _valid_ohlcv_candles()
    for candle in candles:
        candle["is_closed"] = True
    candles[20]["is_closed"] = "true"
    with pytest.raises(ValueError, match="finality metadata must be present and boolean"):
        analyze_candles(candles)
