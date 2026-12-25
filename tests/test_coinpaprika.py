import json

import pytest

from app.exchanges.coinpaprika import CoinPaprikaAdapter, CoinPaprikaDataError


def _ticker(index, market_cap):
    return {
        "id": f"coin-{index}",
        "name": f"Coin {index}",
        "symbol": f"c{index}",
        "rank": index,
        "last_updated": 1798118400,
        "quotes": {"USD": {
            "price": 10 + index,
            "market_cap": market_cap,
            "volume_24h": 1000 + index,
            "percent_change_24h": 1.25,
        }},
    }


def test_top_100_is_sorted_by_market_cap_and_normalized_without_api_key():
    calls = []
    payload = [_ticker(i, (101 - i) * 1000) for i in range(1, 101)]

    def fake_http_get(url, timeout):
        calls.append(url)
        assert url.startswith("https://api.coinpaprika.com/v1/tickers")
        assert "quotes=USD" in url
        return json.dumps(payload).encode()

    adapter = CoinPaprikaAdapter(http_get=fake_http_get)
    result = adapter.get_top_market_cap()

    assert len(calls) == 1
    assert len(result["coins"]) == 100
    assert [coin["market_cap_usd"] for coin in result["coins"]] == sorted(
        [coin["market_cap_usd"] for coin in result["coins"]], reverse=True
    )
    assert result["coins"][0]["name"] == "Coin 1"
    assert result["coins"][0]["symbol"] == "C1"
    assert result["coins"][0]["market_cap_rank"] == 1
    assert result["coins"][0]["source_timestamp"].endswith("+00:00")
    assert result["live_verified"] is False
    assert "personal use" in " ".join(result["limitations"])


def test_top_100_cache_avoids_repeated_provider_calls():
    calls = []
    payload = [_ticker(i, (101 - i) * 1000) for i in range(1, 101)]

    def fake_http_get(url, timeout):
        calls.append(url)
        return json.dumps(payload).encode()

    adapter = CoinPaprikaAdapter(http_get=fake_http_get)
    first = adapter.get_top_market_cap()
    second = adapter.get_top_market_cap()

    assert len(calls) == 1
    assert first["cache_status"] == "fresh"
    assert second["cache_status"] == "cached"
    assert second["cache_age_seconds"] >= 0


def test_top_100_rejects_incomplete_provider_payload():
    adapter = CoinPaprikaAdapter(
        http_get=lambda url, timeout: json.dumps([_ticker(1, 100)]).encode()
    )
    with pytest.raises(CoinPaprikaDataError, match="fewer than 100"):
        adapter.get_top_market_cap()


def test_top_100_keeps_named_assets_when_price_or_market_cap_is_missing():
    payload = [_ticker(i, (101 - i) * 1000) for i in range(1, 101)]
    payload[1]["quotes"]["USD"]["price"] = None
    payload[99]["quotes"]["USD"]["market_cap"] = None

    adapter = CoinPaprikaAdapter(
        http_get=lambda url, timeout: json.dumps(payload).encode()
    )
    result = adapter.get_top_market_cap()

    assert len(result["coins"]) == 100
    assert result["coins"][1]["name"] == "Coin 2"
    assert result["coins"][1]["price_usd"] is None
    assert result["coins"][1]["missing_fields"] == ["price"]
    assert result["coins"][-1]["name"] == "Coin 100"
    assert result["coins"][-1]["market_cap_usd"] is None
    assert result["coins"][-1]["missing_fields"] == ["market_cap"]


def test_top_100_rejects_malformed_payload():
    adapter = CoinPaprikaAdapter(http_get=lambda url, timeout: b"not-json")
    with pytest.raises(CoinPaprikaDataError, match="malformed JSON"):
        adapter.get_top_market_cap()


def test_top_100_rejects_limit_outside_supported_range():
    adapter = CoinPaprikaAdapter(http_get=lambda url, timeout: b"[]")
    with pytest.raises(ValueError, match="between 10 and 100"):
        adapter.get_top_market_cap(limit=101)

def test_top_100_keeps_named_assets_with_non_finite_market_caps_unranked_last():
    payload = [_ticker(i, (101 - i) * 1000) for i in range(1, 101)]
    payload[0]["quotes"]["USD"]["market_cap"] = float("nan")
    adapter = CoinPaprikaAdapter(
        http_get=lambda url, timeout: json.dumps(payload).encode()
    )

    result = adapter.get_top_market_cap()

    assert len(result["coins"]) == 100
    assert result["coins"][-1]["name"] == "Coin 1"
    assert result["coins"][-1]["market_cap_usd"] is None
    assert result["coins"][-1]["missing_fields"] == ["market_cap"]


def test_top_100_normalizes_invalid_optional_metrics_and_unusable_timestamps():
    payload = [_ticker(i, (101 - i) * 1000) for i in range(1, 101)]
    payload[0]["quotes"]["USD"]["volume_24h"] = float("nan")
    payload[0]["quotes"]["USD"]["percent_change_24h"] = "not-a-number"
    payload[0]["last_updated"] = 10 ** 100

    result = CoinPaprikaAdapter(
        http_get=lambda url, timeout: json.dumps(payload).encode()
    ).get_top_market_cap()

    first = result["coins"][0]
    assert first["volume_24h_usd"] is None
    assert first["change_24h_pct"] is None
    assert first["source_timestamp"] is None
    assert first["data_status"] == "partial_market_data"
    assert {"volume_24h", "change_24h"} <= set(first["missing_fields"])



def test_market_mover_ranking_matches_raw_coinpaprika_ticker_values():
    from datetime import datetime, timezone
    from app.main import _build_top_market_movers

    now = int(datetime.now(timezone.utc).timestamp())
    payload = [_ticker(i, (101 - i) * 1000) for i in range(1, 101)]
    for item in payload:
        item["last_updated"] = now
    payload[0]["quotes"]["USD"]["percent_change_24h"] = 15.0
    payload[1]["quotes"]["USD"]["percent_change_24h"] = 10.0
    payload[2]["quotes"]["USD"]["percent_change_24h"] = -9.0
    payload[3]["quotes"]["USD"]["percent_change_24h"] = -20.0
    payload[4]["symbol"] = "USDT"
    payload[4]["quotes"]["USD"]["percent_change_24h"] = 50.0
    payload[5]["symbol"] = "DUP"
    payload[6]["symbol"] = "DUP"

    provider = CoinPaprikaAdapter(
        http_get=lambda url, timeout: json.dumps(payload).encode()
    )
    top_100 = provider.get_top_market_cap()
    movers = _build_top_market_movers(top_100["coins"])

    assert [row["symbol"] for row in movers["gainers"][:2]] == ["C1", "C2"]
    assert [row["change_24h_pct"] for row in movers["losers"][:2]] == [-20.0, -9.0]
    assert "USDT" not in [row["symbol"] for row in movers["gainers"] + movers["losers"]]
    assert "DUP" not in [row["symbol"] for row in movers["gainers"] + movers["losers"]]
    assert all(row["source_timestamp"].endswith("+00:00") for row in movers["gainers"] + movers["losers"])
