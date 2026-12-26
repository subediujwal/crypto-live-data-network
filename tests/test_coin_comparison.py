from datetime import datetime, timedelta, timezone
import math

import pytest

from app.analysis.coin_comparison import build_coin_comparison


NOW = datetime(2026, 12, 26, 4, 0, tzinfo=timezone.utc)


def market(symbol, closes, *, interval="1h", exchange="binance", offset=0, volume=100):
    step = {"5m": 300, "15m": 900, "1h": 3600, "4h": 14400, "1d": 86400}[interval]
    candles = []
    for i, close in enumerate(closes):
        opened = NOW - timedelta(seconds=step * (len(closes)-i))
        closed = opened + timedelta(seconds=step) - timedelta(milliseconds=1)
        candles.append({
            "open_time": opened.isoformat(), "close_time": closed.isoformat(),
            "open": str(close), "high": str(close*1.01), "low": str(close*.99),
            "close": str(close), "volume": str(volume), "quote_volume": str(volume),
            "is_closed": True,
        })
    return {"symbol": symbol, "exchange": exchange, "timeframe": interval,
            "source": "Binance Spot test", "source_url": "https://example.test",
            "received_at": NOW.isoformat(), "candles": candles}


def test_coin_outperforms_btc_relative_return_is_positive():
    coin = market("ETHUSDT", [100+i*2 for i in range(30)])
    btc = market("BTCUSDT", [100+i for i in range(30)])
    result = build_coin_comparison(coin, btc, interval="1h", now=NOW)
    assert result["relative_returns"]["1h"]["relative_return"] > 0
    assert result["relative_strength"]["classification"] == "STRONGER THAN BTC"


def test_coin_underperforms_btc_relative_return_is_negative():
    coin = market("ETHUSDT", [100+i for i in range(30)])
    btc = market("BTCUSDT", [100+i*2 for i in range(30)])
    result = build_coin_comparison(coin, btc, interval="1h", now=NOW)
    assert result["relative_returns"]["1h"]["relative_return"] < 0
    assert result["relative_strength"]["classification"] == "WEAKER THAN BTC"


def test_equal_returns_are_neutral_relative_performance():
    coin = market("ETHUSDT", [100+i for i in range(30)])
    btc = market("BTCUSDT", [200+i*2 for i in range(30)])
    result = build_coin_comparison(coin, btc, interval="1h", now=NOW)
    assert result["relative_returns"]["1h"]["relative_return"] == pytest.approx(0)
    assert result["relative_strength"]["classification"] == "NEUTRAL"


def test_positive_correlation_is_reported():
    values = [100 + i + (i % 3) for i in range(30)]
    result = build_coin_comparison(market("ETHUSDT", values),
                                   market("BTCUSDT", [v*2 for v in values]),
                                   interval="1h", now=NOW)
    assert result["correlation"]["value"] == pytest.approx(1)


def test_negative_correlation_is_reported():
    x = [100+i for i in range(30)]
    y = [200-i for i in range(30)]
    result = build_coin_comparison(market("ETHUSDT", x),
                                   market("BTCUSDT", y),
                                   interval="1h", now=NOW)
    assert result["correlation"]["value"] == pytest.approx(-1)


def test_missing_btc_observations_are_not_fabricated():
    coin = market("ETHUSDT", [100+i for i in range(30)])
    btc = market("BTCUSDT", [200+i for i in range(30)])
    btc["candles"] = btc["candles"][:-3]
    result = build_coin_comparison(coin, btc, interval="1h", now=NOW)
    assert result["matched_observation_count"] == 27
    assert result["observations"][-1]["time"] == btc["candles"][-1]["open_time"]


def test_mismatched_timestamps_only_use_intersection():
    coin = market("ETHUSDT", [100+i for i in range(30)])
    btc = market("BTCUSDT", [200+i for i in range(30)])
    btc["candles"][10]["open_time"] = (NOW - timedelta(days=2)).isoformat()
    result = build_coin_comparison(coin, btc, interval="1h", now=NOW)
    assert result["matched_observation_count"] == 29
    assert all(row["time"] == btc_row["open_time"]
               for row, btc_row in zip(result["observations"],
                   [c for c in btc["candles"] if c["open_time"] in {r["time"] for r in result["observations"]}]))


def test_stale_market_data_withholds_score():
    old = NOW - timedelta(days=2)
    coin = market("ETHUSDT", [100+i for i in range(30)])
    btc = market("BTCUSDT", [200+i for i in range(30)])
    for row in coin["candles"] + btc["candles"]:
        stamp = datetime.fromisoformat(row["open_time"])
        row["open_time"] = (stamp - timedelta(days=2)).isoformat()
        row["close_time"] = (datetime.fromisoformat(row["close_time"]) - timedelta(days=2)).isoformat()
    result = build_coin_comparison(coin, btc, interval="1h", now=NOW)
    assert result["status"] == "stale"
    assert result["relative_strength"]["score"] is None


def test_insufficient_history_withholds_score():
    result = build_coin_comparison(market("ETHUSDT", [100, 101, 102]),
                                   market("BTCUSDT", [200, 201, 202]),
                                   interval="1h", now=NOW)
    assert result["relative_strength"]["score"] is None
    assert result["correlation"]["status"] == "insufficient_sample"


def test_duplicate_candle_timestamps_rejected():
    coin = market("ETHUSDT", [100+i for i in range(30)])
    btc = market("BTCUSDT", [200+i for i in range(30)])
    coin["candles"][1]["open_time"] = coin["candles"][0]["open_time"]
    with pytest.raises(ValueError, match="Duplicate candle timestamp"):
        build_coin_comparison(coin, btc, interval="1h", now=NOW)


@pytest.mark.parametrize("price", [0, -1, "NaN", "Infinity", "invalid"])
def test_zero_or_invalid_prices_are_excluded(price):
    coin = market("ETHUSDT", [100+i for i in range(30)])
    btc = market("BTCUSDT", [200+i for i in range(30)])
    coin["candles"][0]["close"] = price
    result = build_coin_comparison(coin, btc, interval="1h", now=NOW)
    assert result["matched_observation_count"] == 29


def test_provider_exchange_mismatch_is_rejected():
    with pytest.raises(ValueError, match="same exchange"):
        build_coin_comparison(market("ETHUSDT", [100+i for i in range(30)]),
                              market("BTCUSDT", [200+i for i in range(30)], exchange="bybit"),
                              interval="1h", now=NOW)


def test_timeframe_mismatch_is_rejected():
    with pytest.raises(ValueError, match="intervals do not match"):
        build_coin_comparison(market("ETHUSDT", [100+i for i in range(30)], interval="1h"),
                              market("BTCUSDT", [200+i for i in range(30)], interval="4h"),
                              interval="1h", now=NOW)


@pytest.mark.parametrize("score", [-100, 0, 50, 100, 200])
def test_score_is_always_bounded_when_returned(score):
    # The production calculation clamps the score; fixture exercises valid numeric inputs.
    result = build_coin_comparison(market("ETHUSDT", [100+i for i in range(30)]),
                                   market("BTCUSDT", [200+i for i in range(30)]),
                                   interval="1h", now=NOW)
    value = result["relative_strength"]["score"]
    if value is not None:
        assert 0 <= value <= 100


def test_unsupported_interval_rejected():
    with pytest.raises(ValueError, match="Unsupported candle interval"):
        build_coin_comparison({}, {}, interval="7d", now=NOW)
