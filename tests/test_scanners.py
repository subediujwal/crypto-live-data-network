import pytest

from app.analysis.scanners import (
    build_breakout_item,
    build_volatility_item,
    rank_volatility_items,
)


def _market(candles):
    return {
        "exchange":"binance","source":"Binance Spot OHLCV",
        "source_url":"https://api.binance.com/api/v3/klines",
        "received_at":"2026-12-24T12:00:00+00:00",
        "data_status":"historical_ohlcv","candles":candles,
    }


def _trend_candles(direction="bullish"):
    rows=[]
    for index in range(60):
        close=100+index*0.05+index*index*0.002 if direction=="bullish" else 110-index*0.05-index*index*0.002
        rows.append({
            "open":str(close-0.02),"high":str(close+0.05),"low":str(close-0.05),
            "close":str(close),"volume":"100","is_closed":True,
            "close_time":f"2026-12-{1+index//24:02d}T{index%24:02d}:00:00+00:00",
        })
    rows[-1]["volume"]="300"
    return rows


def test_volatility_scanner_uses_completed_candles_and_normalizes_atr():
    candles=_trend_candles()
    candles.append({"open":"200","high":"201","low":"199","close":"200",
                    "volume":"10000","is_closed":False})
    item=build_volatility_item("BTCUSDT",_market(candles),"1h")
    assert item["latest_close"] == float(candles[-2]["close"])
    assert item["completed_candles"] == 60
    assert item["atr_pct"] > 0
    assert item["realized_volatility_pct_per_candle"] >= 0
    assert item["last_completed_candle_time"] == candles[-2]["close_time"]


def test_volatility_ranking_assigns_relative_regimes():
    items=[
        {"symbol":"A","atr_pct":4.0},
        {"symbol":"B","atr_pct":3.0},
        {"symbol":"C","atr_pct":2.0},
        {"symbol":"D","atr_pct":1.0},
    ]
    ranked=rank_volatility_items(items)
    assert [item["symbol"] for item in ranked] == ["A","B","C","D"]
    assert [item["volatility_regime"] for item in ranked] == ["high","normal","normal","low"]


def test_breakout_scanner_confirms_bullish_breakout_with_prior_volume_baseline():
    item=build_breakout_item("BTCUSDT",_market(_trend_candles("bullish")),"4h")
    assert item["status"] == "confirmed_bullish_breakout"
    assert item["direction"] == "bullish"
    assert item["breakout_level"] is not None
    assert item["breakout_volume_ratio_20"] == 3.0
    assert item["volume_confirmation"] is True
    assert item["trend_confirmation"] is True


def test_breakout_scanner_confirms_bearish_breakout():
    item=build_breakout_item("ETHUSDT",_market(_trend_candles("bearish")),"4h")
    assert item["status"] == "confirmed_bearish_breakout"
    assert item["direction"] == "bearish"
    assert item["momentum_confirmation"] is True


def test_breakout_scanner_ignores_unfinished_candle():
    candles=_trend_candles("bullish")
    closed_close=float(candles[-1]["close"])
    candles.append({"open":"1","high":"1000","low":"0","close":"900",
                    "volume":"999999","is_closed":False})
    item=build_breakout_item("BTCUSDT",_market(candles),"4h")
    assert item["latest_close"] == closed_close
    assert item["completed_candles"] == 60


def test_scanners_require_sufficient_completed_history():
    with pytest.raises(ValueError):
        build_volatility_item("BTCUSDT",_market(_trend_candles()[:20]),"1h")
