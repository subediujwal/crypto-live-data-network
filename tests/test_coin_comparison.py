from datetime import datetime, timedelta, timezone
import math

import pytest

from app.analysis.coin_comparison import build_coin_comparison, bounded_score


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


def test_correlation_is_reported_per_horizon_with_sample_limits():
    values = [100+i+(i%3) for i in range(40)]
    result = build_coin_comparison(
        market("ETHUSDT", values, interval="1h"),
        market("BTCUSDT", [v*2 for v in values], interval="1h"),
        interval="1h", now=NOW,
    )
    assert result["correlation_by_horizon"]["1h"]["status"] == "insufficient_sample"
    assert result["correlation_by_horizon"]["24h"]["status"] == "available"
    assert result["correlation_by_horizon"]["7d"]["status"] == "insufficient_history"


def test_negative_correlation_is_reported():
    x, y = [100.0], [200.0]
    for i in range(1, 30):
        x.append(x[-1] * (1.01 if i % 2 else 0.99))
        y.append(y[-1] * (0.99 if i % 2 else 1.01))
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
    assert result["synchronized_observation_count"] == 29
    assert result["matched_observation_count"] == 19
    assert result["discarded_noncontiguous_observation_count"] == 10
    assert all(
        (datetime.fromisoformat(right["time"]) - datetime.fromisoformat(left["time"])).total_seconds() == 3600
        for left, right in zip(result["observations"], result["observations"][1:])
    )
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
    assert result["relative_returns"]["24h"]["status"] == "stale"
    assert result["correlation"]["status"] == "stale"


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


@pytest.mark.parametrize(("value", "expected"), [(-10, 0), (0, 0), (50, 50), (100, 100), (120, 100)])
def test_score_clamp_boundaries(value, expected):
    assert bounded_score(value) == expected


def test_api_response_schema_and_unique_identity(monkeypatch):
    from fastapi.testclient import TestClient
    from app import main

    main._COIN_COMPARISON_CACHE.clear()
    def research(asset_id):
        symbol, name = ("ETH", "Ethereum") if asset_id == "80" else ("BTC", "Bitcoin")
        return {"sections": {"quote": {"data": {"symbol": symbol, "name": name}}}}
    def directory(*, search, page, limit):
        if search.upper() == "ETH":
            return {"coins": [{"id": "80", "symbol": "ETH", "name": "Ethereum"}]}
        return {"coins": [{"id": "90", "symbol": "BTC", "name": "Bitcoin"}]}
    def candles(pair, interval, limit, *, server_time_ms):
        return market(pair, [100+i if pair == "ETHUSDT" else 200+i for i in range(30)], interval=interval)
    monkeypatch.setattr(main.coinlore_adapter, "get_coin_research", research)
    monkeypatch.setattr(main.coinlore_adapter, "get_directory", directory)
    monkeypatch.setattr(main.binance_adapter, "get_server_time_ms", lambda **kwargs: int(NOW.timestamp() * 1000))
    monkeypatch.setattr(main.binance_adapter, "get_klines", candles)
    response = TestClient(main.app).get("/api/v1/coin-comparison/80/bitcoin?interval=1h")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "public, max-age=5"
    body = response.json()
    assert body["coin"] == {"id": "80", "name": "Ethereum", "symbol": "ETH", "pair": "ETHUSDT", "coinpaprika_id": "eth-ethereum"}
    assert body["identity_mapping_verified"] is True
    assert body["bitcoin"]["pair"] == "BTCUSDT"
    assert body["interval"] == "1h"
    assert body["server_time_timestamp"] == NOW.isoformat()
    assert body["relative_strength"]["label"] == "Evidence weight, not probability of profit."
    assert isinstance(body["observations"], list)
    assert "source_timestamps" in body and "freshness" in body and "methodology" in body
    assert body["rsi"]["period"] == 14
    assert body["rsi"]["coin"] is not None and body["rsi"]["bitcoin"] is not None


def test_duplicate_ticker_identity_is_rejected_by_api(monkeypatch):
    from fastapi.testclient import TestClient
    from app import main

    main._COIN_COMPARISON_CACHE.clear()
    monkeypatch.setattr(main.coinlore_adapter, "get_coin_research", lambda asset_id: {
        "sections": {"quote": {"data": (
            {"symbol": "ETH", "name": "Ethereum"} if asset_id == "80"
            else {"symbol": "BTC", "name": "Bitcoin"}
        )}}
    })
    monkeypatch.setattr(main.coinlore_adapter, "get_directory", lambda **kwargs: {
        "coins": [{"id": "80", "symbol": "ETH", "name": "Ethereum"},
                  {"id": "9999", "symbol": "ETH", "name": "Wrapped Ethereum"}]
    } if kwargs["search"] == "ETH" else {"coins": [{"id": "90", "symbol": "BTC", "name": "Bitcoin"}]})
    response = TestClient(main.app).get("/api/v1/coin-comparison/80/bitcoin")
    assert response.status_code == 409
    assert response.json()["detail"]["reason"] == "asset_resolution_failed"


def test_provider_failure_is_unavailable_not_fabricated(monkeypatch):
    from fastapi.testclient import TestClient
    from app import main

    main._COIN_COMPARISON_CACHE.clear()
    monkeypatch.setattr(main.coinlore_adapter, "get_coin_research", lambda asset_id: {
        "sections": {"quote": {"data": (
            {"symbol": "ETH", "name": "Ethereum"} if asset_id == "80"
            else {"symbol": "BTC", "name": "Bitcoin"}
        )}}
    })
    monkeypatch.setattr(main.coinlore_adapter, "get_directory", lambda **kwargs: {
        "coins": [{"id": "80", "symbol": "ETH", "name": "Ethereum"}] if kwargs["search"] == "ETH"
        else [{"id": "90", "symbol": "BTC", "name": "Bitcoin"}]
    })
    monkeypatch.setattr(main.binance_adapter, "get_server_time_ms", lambda **kwargs: int(NOW.timestamp() * 1000))
    monkeypatch.setattr(main.binance_adapter, "get_klines", lambda *a, **k: (_ for _ in ()).throw(main.ExchangeDataError("provider down", status_code=503)))
    response = TestClient(main.app).get("/api/v1/coin-comparison/80/bitcoin")
    assert response.status_code == 503
    assert response.json()["detail"]["data_status"] == "unavailable"


def test_frontend_exposes_comparison_charts_and_unavailable_states():
    from pathlib import Path
    source = Path("app/web/coin-detail.js").read_text()
    assert "data-cd-timeframe" in source
    assert "Coin vs Bitcoin" in source
    assert "Normalized relative performance" in source
    assert "Coin/BTC ratio" in source
    assert "state.comparisonError" in source
    assert "INSUFFICIENT DATA" in source
    assert "details in the coin comparison drawer" in Path("app/web/app.js").read_text()


def test_daily_candles_do_not_mislabel_one_day_return_as_one_hour():
    result = build_coin_comparison(
        market("ETHUSDT", [100+i for i in range(40)], interval="1d"),
        market("BTCUSDT", [200+i for i in range(40)], interval="1d"),
        interval="1d", now=NOW,
    )
    assert result["relative_returns"]["1h"]["status"] == "unavailable_for_interval"
    assert result["correlation_by_horizon"]["1h"]["status"] == "unavailable_for_interval"
    assert result["relative_returns"]["24h"]["status"] == "available"


def test_seven_day_score_uses_seven_day_relative_return():
    coin = market("ETHUSDT", [100+i*2 for i in range(40)], interval="1d")
    btc = market("BTCUSDT", [100+i for i in range(40)], interval="1d")
    result = build_coin_comparison(coin, btc, interval="1d", score_horizon="7d", now=NOW)
    assert result["score_horizon"] == "7d"
    assert result["relative_strength"]["score"] > 50


def test_unsupported_interval_rejected():
    with pytest.raises(ValueError, match="Unsupported candle interval"):
        build_coin_comparison({}, {}, interval="7d", now=NOW)


def test_stale_btc_receipt_withholds_comparison_even_when_candles_are_recent():
    coin = market("ETHUSDT", [100+i for i in range(30)])
    btc = market("BTCUSDT", [200+i for i in range(30)])
    btc["received_at"] = (NOW - timedelta(minutes=3)).isoformat()
    result = build_coin_comparison(coin, btc, interval="1h", now=NOW)
    assert result["status"] == "stale"
    assert result["freshness"]["bitcoin_receipt_age_seconds"] == pytest.approx(180)
    assert result["relative_strength"]["score"] is None


def test_coin_and_btc_close_time_skew_withholds_score():
    coin = market("ETHUSDT", [100+i for i in range(30)])
    btc = market("BTCUSDT", [200+i for i in range(30)])
    for candle in btc["candles"]:
        close = datetime.fromisoformat(candle["close_time"]) + timedelta(milliseconds=1500)
        candle["close_time"] = close.isoformat()
    result = build_coin_comparison(coin, btc, interval="1h", now=NOW)
    assert result["status"] == "stale"
    assert result["freshness"]["close_time_skew_ms"] == pytest.approx(1500)
    assert result["relative_strength"]["score"] is None


def test_candle_close_duration_must_match_requested_interval():
    coin = market("ETHUSDT", [100+i for i in range(30)])
    btc = market("BTCUSDT", [200+i for i in range(30)])
    coin["candles"][0]["close_time"] = (
        datetime.fromisoformat(coin["candles"][0]["open_time"]) + timedelta(minutes=20)
    ).isoformat()
    result = build_coin_comparison(coin, btc, interval="1h", now=NOW)
    assert result["synchronized_observation_count"] == 29
    assert result["matched_observation_count"] == 29


def test_non_finite_score_is_rejected():
    with pytest.raises(ValueError, match="finite"):
        bounded_score(float("nan"))


def test_future_candle_close_timestamp_withholds_comparison():
    coin = market("ETHUSDT", [100+i for i in range(30)])
    btc = market("BTCUSDT", [200+i for i in range(30)])
    for candle in coin["candles"][-1:] + btc["candles"][-1:]:
        candle["open_time"] = (
            datetime.fromisoformat(candle["open_time"]) + timedelta(seconds=10)
        ).isoformat()
        candle["close_time"] = (
            datetime.fromisoformat(candle["close_time"]) + timedelta(seconds=10)
        ).isoformat()
    result = build_coin_comparison(coin, btc, interval="1h", now=NOW)
    assert result["status"] == "stale"
    assert result["freshness"]["age_seconds"] == pytest.approx(-9.999)
    assert result["relative_strength"]["score"] is None

def test_gap_quality_is_measured_before_splitting_and_only_latest_run_is_used():
    coin = market("ETHUSDT", [100+i for i in range(30)])
    btc = market("BTCUSDT", [200+i for i in range(30)])
    # Move the older half back by two hours, creating a three-hour adjacent gap
    # while preserving the latest candle timestamps and freshness.
    for candle in coin["candles"][:15] + btc["candles"][:15]:
        candle["open_time"] = (datetime.fromisoformat(candle["open_time"]) - timedelta(hours=2)).isoformat()
        candle["close_time"] = (datetime.fromisoformat(candle["close_time"]) - timedelta(hours=2)).isoformat()
    result = build_coin_comparison(coin, btc, interval="1h", now=NOW)
    quality = result["data_quality"]
    assert quality["total_synchronized_samples"] == 30
    assert quality["latest_run_samples"] == 15
    assert quality["discarded_samples"] == 15
    assert quality["observed_max_gap_seconds"] == pytest.approx(3 * 3600)
    assert quality["latest_run_max_gap_seconds"] == pytest.approx(3600)
    assert quality["gap_detected"] is True
    assert result["relative_returns"]["24h"]["relative_return"] is None
    assert result["relative_returns"]["24h"]["status"] == "insufficient_history"
    assert result["correlation_by_horizon"]["24h"]["value"] is None
    assert result["correlation_by_horizon"]["24h"]["status"] == "insufficient_history"


@pytest.mark.parametrize("interval", ["4h", "1d"])
def test_sub_interval_horizons_are_unavailable_not_fabricated(interval):
    result = build_coin_comparison(
        market("ETHUSDT", [100+i for i in range(40)], interval=interval),
        market("BTCUSDT", [200+i for i in range(40)], interval=interval),
        interval=interval, now=NOW,
    )
    assert result["relative_returns"]["1h"]["status"] == "unavailable_for_interval"
    assert result["relative_returns"]["1h"]["relative_return"] is None
    assert result["correlation_by_horizon"]["1h"]["status"] == "unavailable_for_interval"
    assert result["correlation_by_horizon"]["1h"]["value"] is None


@pytest.mark.parametrize("n,expected", [(201, "available"), (41, "insufficient_history")])
def test_seven_day_hourly_horizon_requires_full_window(n, expected):
    values = [100 + i + (i % 7) for i in range(n)]
    result = build_coin_comparison(
        market("ETHUSDT", values), market("BTCUSDT", [v * 2 for v in values]),
        interval="1h", now=NOW,
    )
    item = result["correlation_by_horizon"]["7d"]
    assert item["status"] == expected
    if n == 201:
        assert item["sample_pairs"] == 168
        assert item["value"] is not None
    else:
        assert item["sample_pairs"] == 40
        assert item["value"] is None


def test_7d_1d_insufficient_sample_not_history():
    values = [100 + i + (i % 5) for i in range(41)]
    result = build_coin_comparison(
        market("ETHUSDT", values, interval="1d"),
        market("BTCUSDT", [v * 2 for v in values], interval="1d"),
        interval="1d", now=NOW,
    )
    assert result["relative_returns"]["7d"]["status"] == "available"
    assert result["correlation_by_horizon"]["7d"]["status"] == "insufficient_sample"
    assert result["correlation_by_horizon"]["7d"]["sample_pairs"] == 7
    assert result["correlation_by_horizon"]["7d"]["status"] != "insufficient_history"


def test_thirty_day_daily_horizon_boundary_is_available():
    values = [100 + i + (i % 4) for i in range(32)]
    result = build_coin_comparison(
        market("ETHUSDT", values, interval="1d"),
        market("BTCUSDT", [v * 2 for v in values], interval="1d"),
        interval="1d", now=NOW,
    )
    assert result["relative_returns"]["30d"]["status"] == "available"
    assert result["correlation_by_horizon"]["30d"]["status"] == "available"
    assert result["correlation_by_horizon"]["30d"]["sample_pairs"] == 30


@pytest.mark.parametrize("interval", ["4h", "1d"])
def test_one_hour_horizon_is_unavailable_for_coarser_intervals(interval):
    values = [100 + i + (i % 3) for i in range(40)]
    result = build_coin_comparison(
        market("ETHUSDT", values, interval=interval),
        market("BTCUSDT", [v * 2 for v in values], interval=interval),
        interval=interval, now=NOW,
    )
    for metric in ("relative_returns", "correlation_by_horizon"):
        assert result[metric]["1h"]["status"] == "unavailable_for_interval"
        assert result[metric]["1h"].get("value") is None if metric == "correlation_by_horizon" else result[metric]["1h"]["relative_return"] is None


def test_historical_gap_is_measured_but_only_latest_run_drives_horizons():
    values = [100 + i + (i % 11) for i in range(1201)]
    coin = market("ETHUSDT", values)
    btc = market("BTCUSDT", [v * 2 + (i % 5) for i, v in enumerate(values)])
    coin["candles"].pop(720)
    btc["candles"].pop(720)
    result = build_coin_comparison(coin, btc, interval="1h", now=NOW)
    quality = result["data_quality"]
    assert quality["observed_max_gap_seconds"] >= 7200
    assert quality["continuous_segments"] == 2
    assert quality["latest_run_samples"] == 480
    assert result["correlation_by_horizon"]["30d"]["status"] == "insufficient_history"
    assert result["correlation_by_horizon"]["7d"]["status"] == "available"
    assert result["correlation_by_horizon"]["24h"]["sample_pairs"] == 24
    assert result["correlation_by_horizon"]["24h"]["value"] is not None


def test_invalid_timestamp_on_one_leg_is_excluded_and_gap_remains_visible():
    """An invalid BTC timestamp removes that observation from both synchronized legs."""
    values = [100 + i + (i % 7) for i in range(30)]
    coin = market("ETHUSDT", values)
    btc = market("BTCUSDT", [v * 2 for v in values])
    btc["candles"][15]["open_time"] = "not-a-date"
    result = build_coin_comparison(coin, btc, interval="1h", now=NOW)
    assert result["data_quality"]["synchronized_samples"] == 29
    # The omitted hourly row leaves a two-hour adjacent timestamp gap.
    assert result["data_quality"]["observed_max_gap_seconds"] == pytest.approx(7200)
    assert all(row["time"] != "not-a-date" for row in result["observations"])


def test_identity_mapping_accepts_coinlore_id_and_coinpaprika_slug(monkeypatch):
    from fastapi.testclient import TestClient
    from app import main

    main._COIN_COMPARISON_CACHE.clear()
    monkeypatch.setattr(main.coinlore_adapter, "get_coin_research", lambda asset_id: {
        "sections": {"quote": {"data": {"symbol": "ETH", "name": "Ethereum"}}}
    })
    monkeypatch.setattr(main.coinlore_adapter, "get_directory", lambda **kwargs: {
        "coins": [{"id": "80", "symbol": "ETH", "name": "Ethereum"}]
    } if kwargs["search"] == "ETH" else {
        "coins": [{"id": "90", "symbol": "BTC", "name": "Bitcoin"}]
    })
    monkeypatch.setattr(main.binance_adapter, "get_server_time_ms", lambda **kwargs: int(NOW.timestamp() * 1000))
    monkeypatch.setattr(main.binance_adapter, "get_klines", lambda pair, interval, limit, **kwargs:
                        market(pair, [100+i for i in range(30)], interval=interval))
    client = TestClient(main.app)
    numeric = client.get("/api/v1/coin-comparison/80/bitcoin")
    slug = client.get("/api/v1/coin-comparison/eth-ethereum/bitcoin")
    assert numeric.status_code == slug.status_code == 200
    assert numeric.json()["coin"]["id"] == slug.json()["coin"]["id"] == "80"
    assert numeric.json()["coin"]["pair"] == slug.json()["coin"]["pair"] == "ETHUSDT"
    assert slug.json()["coin"]["coinpaprika_id"] == "eth-ethereum"
    assert slug.json()["identity_mapping_verified"] is True


def test_unknown_identity_returns_unavailable_asset_resolution_failed(monkeypatch):
    from fastapi.testclient import TestClient
    from app import main

    calls = []
    monkeypatch.setattr(main.coinlore_adapter, "get_coin_research", lambda *args: calls.append(args))
    response = TestClient(main.app).get("/api/v1/coin-comparison/not-a-verified-coin/bitcoin")
    assert response.status_code == 409
    assert response.json()["detail"]["status"] == "unavailable"
    assert response.json()["detail"]["reason"] == "asset_resolution_failed"
    assert calls == []



def test_coin_research_accepts_exact_coinpaprika_slug(monkeypatch):
    from fastapi.testclient import TestClient
    from app import main

    seen = []
    monkeypatch.setattr(main.coinlore_adapter, "get_coin_research", lambda asset_id: (
        seen.append(asset_id) or {
            "schema_version": "1.0", "asset_id": asset_id, "source": "CoinLore",
            "source_url": "https://www.coinlore.com/", "requested_at": NOW.isoformat(),
            "received_at": NOW.isoformat(), "data_status": "complete",
            "live_verified": False, "available_sections": [],
            "unavailable_sections": [], "sections": {}, "limitations": [],
        }
    ))
    response = TestClient(main.app).get("/api/v1/coin-research/btc-bitcoin")
    assert response.status_code == 200
    assert response.json()["asset_id"] == "90"
    assert seen == ["90"]


def test_coin_research_rejects_unknown_slug_without_guessing(monkeypatch):
    from fastapi.testclient import TestClient
    from app import main

    calls = []
    monkeypatch.setattr(main.coinlore_adapter, "get_coin_research", lambda asset_id: calls.append(asset_id))
    response = TestClient(main.app).get("/api/v1/coin-research/xyz-random-slug")
    assert response.status_code == 404
    assert response.json()["detail"]["reason"] == "unsupported_pair"
    assert calls == []


def test_sub_twenty_pair_horizon_prioritizes_insufficient_sample_over_history():
    result = build_coin_comparison(
        market("ETHUSDT", [100, 101, 103], interval="1d"),
        market("BTCUSDT", [200, 202, 206], interval="1d"),
        interval="1d", now=NOW,
    )
    item = result["correlation_by_horizon"]["7d"]
    assert item["sample_pairs"] == 2
    assert item["status"] == "insufficient_sample"


def test_btc_coinlore_id_and_coinpaprika_slug_resolve_to_same_binance_pair():
    from app.analysis.coin_identity import resolve_coin_identity

    numeric = resolve_coin_identity("90")
    slug = resolve_coin_identity("btc-bitcoin")
    assert numeric is not None and slug is not None
    assert numeric == slug
    assert numeric["binance_pair"] == "BTCUSDT"


def test_unknown_coinpaprika_slug_fails_closed_without_ticker_guess():
    from app.analysis.coin_identity import resolve_coin_identity

    assert resolve_coin_identity("xyz-random-slug") is None
