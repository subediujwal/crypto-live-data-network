import json
from datetime import datetime, timezone

import pytest

from app.exchanges.coingecko import CoinGeckoAdapter, CoinGeckoDataError


def test_directory_loads_catalogue_and_batched_prices_with_provenance():
    now = int(datetime.now(timezone.utc).timestamp())
    calls = []
    def http_get(url, timeout):
        calls.append(url)
        if "/coins/list" in url:
            payload = [
                {"id": "bitcoin", "symbol": "btc", "name": "Bitcoin"},
                {"id": "ethereum", "symbol": "eth", "name": "Ethereum"},
                {"id": "bitcoin", "symbol": "btc", "name": "Bitcoin"},
            ]
        else:
            payload = [
                {"id": "bitcoin", "current_price": 67000.0, "price_change_percentage_24h": 1.5,
                 "market_cap": 1300000000000, "total_volume": 25000000000, "market_cap_rank": 1,
                 "image": "https://coin-images.coingecko.com/coins/images/1/large/bitcoin.png",
                 "last_updated": datetime.now(timezone.utc).isoformat()},
                {"id": "ethereum", "current_price": 3500.0, "price_change_percentage_24h": -0.5,
                 "market_cap": 420000000000, "total_volume": 12000000000, "market_cap_rank": 2,
                 "image": "https://coin-images.coingecko.com/coins/images/279/large/ethereum.png",
                 "last_updated": datetime.now(timezone.utc).isoformat()},
            ]
        return json.dumps(payload).encode()
    adapter = CoinGeckoAdapter(http_get=http_get, api_key="test-key")
    result = adapter.get_directory(page=1, limit=2)
    assert result["catalogue_count"] == 2
    assert result["total"] == 2
    assert result["live_verified"] is False
    assert result["coins"][0]["id"] == "bitcoin"
    assert result["coins"][0]["price_usd"] == 67000
    assert result["coins"][0]["data_status"] == "aggregated_market_data"
    assert result["coins"][0]["market_cap_usd"] == 1300000000000
    assert result["coins"][0]["volume_24h_usd"] == 25000000000
    assert result["coins"][0]["image_url"].startswith("https://coin-images.coingecko.com/")
    assert result["coins"][0]["live_verified"] is False
    assert len(calls) == 2
    assert "/coins/markets" in calls[1]
    second = adapter.get_directory(page=1, limit=2)
    assert len(calls) == 2
    assert second["catalogue_received_at"] == result["catalogue_received_at"]
    assert second["catalogue_cache_age_seconds"] >= 0
    assert all(coin["cache_age_seconds"] >= 0 for coin in second["coins"])


def test_directory_search_matches_symbol_name_and_id():
    adapter = CoinGeckoAdapter(
        http_get=lambda url, timeout: json.dumps([
            {"id": "bitcoin", "symbol": "btc", "name": "Bitcoin"},
            {"id": "wrapped-bitcoin", "symbol": "wbtc", "name": "Wrapped Bitcoin"},
            {"id": "ethereum", "symbol": "eth", "name": "Ethereum"},
        ] if "coins/list" in url else []).encode(),
        api_key="test-key",
    )
    result = adapter.get_directory(search="wbtc", limit=10)
    assert result["total"] == 1
    assert result["coins"][0]["id"] == "wrapped-bitcoin"
    assert result["coins"][0]["price_usd"] is None


@pytest.mark.parametrize("page,limit", [(0, 50), (1, 0), (1, 101)])
def test_directory_rejects_invalid_pagination(page, limit):
    adapter = CoinGeckoAdapter(http_get=lambda *args: b"[]", api_key="test-key")
    with pytest.raises(ValueError):
        adapter.get_directory(page=page, limit=limit)


def test_directory_requires_api_key_without_making_request():
    def should_not_run(*args):
        raise AssertionError("No request should be made without an API key")
    adapter = CoinGeckoAdapter(http_get=should_not_run, api_key="")
    with pytest.raises(CoinGeckoDataError, match="free CoinGecko Demo API key"):
        adapter.get_directory()


def test_global_market_snapshot_normalizes_dominance_and_caches():
    calls = []
    payload = {"data": {
        "total_market_cap": {"usd": 2500000000000},
        "total_volume": {"usd": 90000000000},
        "market_cap_percentage": {"btc": 55.5, "eth": 12.25},
        "market_cap_change_percentage_24h_usd": -1.2,
        "active_cryptocurrencies": 17000,
        "markets": 1400,
        "updated_at": int(datetime.now(timezone.utc).timestamp()),
        "fear_and_greed_index": {"value": 42, "sentiment": "fear"},
    }}
    def http_get(url, timeout):
        calls.append(url)
        return json.dumps(payload).encode()
    adapter = CoinGeckoAdapter(http_get=http_get, api_key="test-key")
    result = adapter.get_global_market()
    assert result["market_cap_usd"] == 2500000000000
    assert result["volume_24h_usd"] == 90000000000
    assert result["btc_dominance_pct"] == 55.5
    assert result["eth_dominance_pct"] == 12.25
    assert result["fear_greed_value"] == 42
    assert result["live_verified"] is False
    cached = adapter.get_global_market()
    assert len(calls) == 1
    assert cached["cache_age_seconds"] >= 0


def test_global_market_rejects_invalid_payload_shape():
    adapter = CoinGeckoAdapter(http_get=lambda url, timeout: b'{"unexpected":{}}', api_key="test-key")
    with pytest.raises(CoinGeckoDataError, match="invalid global"):
        adapter.get_global_market()


def test_market_rankings_sort_volume_gainers_and_losers_with_limited_scope():
    calls = []
    payload = [
        {"id":"bitcoin","name":"Bitcoin","symbol":"btc","current_price":100,"price_change_percentage_24h":2,
         "market_cap":1000,"total_volume":500,"market_cap_rank":1,"image":"https://coin-images.coingecko.com/coins/images/1/large/btc.png"},
        {"id":"ethereum","name":"Ethereum","symbol":"eth","current_price":50,"price_change_percentage_24h":-4,
         "market_cap":500,"total_volume":900,"market_cap_rank":2},
        {"id":"solana","name":"Solana","symbol":"sol","current_price":20,"price_change_percentage_24h":7,
         "market_cap":200,"total_volume":100,"market_cap_rank":3,
         "image":"https://coin-images.coingecko.com/coins/images/4128/large/solana.png"},
        {"id":"xrp","name":"XRP","symbol":"xrp","current_price":1,"price_change_percentage_24h":-1,
         "market_cap":100,"total_volume":1200,"market_cap_rank":4},
    ]
    def http_get(url, timeout):
        calls.append(url)
        return json.dumps(payload).encode()
    adapter = CoinGeckoAdapter(http_get=http_get, api_key="test-key")
    result = adapter.get_market_rankings()
    assert [row["id"] for row in result["top_gainers"]] == ["solana", "bitcoin"]
    assert [row["id"] for row in result["top_losers"]] == ["ethereum", "xrp"]
    assert [row["id"] for row in result["top_volume"]] == ["xrp", "ethereum", "bitcoin", "solana"]
    assert result["universe_count"] == 4
    assert "Top 100" in result["universe_scope"]
    assert result["live_verified"] is False
    assert result["top_gainers"][0]["image_url"].startswith("https://coin-images.coingecko.com/")
    cached = adapter.get_market_rankings()
    assert len(calls) == 1
    assert cached["cache_age_seconds"] >= 0


def test_directory_fetches_requested_ids_in_order_and_reports_missing_ids():
    calls = []
    def http_get(url, timeout):
        calls.append(url)
        if "/coins/list" in url:
            payload = [
                {"id":"bitcoin","symbol":"btc","name":"Bitcoin"},
                {"id":"ethereum","symbol":"eth","name":"Ethereum"},
            ]
        else:
            payload = [
                {"id":"ethereum","current_price":3500,"price_change_percentage_24h":1,
                 "market_cap":400,"total_volume":20,"last_updated":datetime.now(timezone.utc).isoformat()},
                {"id":"bitcoin","current_price":67000,"price_change_percentage_24h":2,
                 "market_cap":1000,"total_volume":50,"last_updated":datetime.now(timezone.utc).isoformat()},
            ]
        return json.dumps(payload).encode()
    adapter = CoinGeckoAdapter(http_get=http_get, api_key="test-key")
    result = adapter.get_directory(ids=["ethereum","bitcoin","not-in-catalogue"])
    assert [coin["id"] for coin in result["coins"]] == ["ethereum","bitcoin"]
    assert result["requested_ids"] == ["ethereum","bitcoin","not-in-catalogue"]
    assert result["missing_ids"] == ["not-in-catalogue"]
    assert "ids=ethereum%2Cbitcoin" in calls[1] or "ids=ethereum,bitcoin" in calls[1]


def test_directory_rejects_duplicate_and_invalid_watchlist_ids():
    adapter = CoinGeckoAdapter(http_get=lambda url, timeout: json.dumps([
        {"id":"bitcoin","symbol":"btc","name":"Bitcoin"}
    ] if "coins/list" in url else []).encode(), api_key="test-key")
    with pytest.raises(ValueError, match="duplicates"):
        adapter.get_directory(ids=["bitcoin","bitcoin"])
    with pytest.raises(ValueError, match="invalid CoinGecko ID"):
        adapter.get_directory(ids=["bitcoin/../secret"])
    with pytest.raises(ValueError, match="between 1 and 50"):
        adapter.get_directory(ids=[])
