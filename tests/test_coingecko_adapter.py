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
            payload = {
                "bitcoin": {"usd": 67000.0, "usd_24h_change": 1.5, "last_updated_at": now},
                "ethereum": {"usd": 3500.0, "usd_24h_change": -0.5, "last_updated_at": now},
            }
        return json.dumps(payload).encode()
    adapter = CoinGeckoAdapter(http_get=http_get, api_key="test-key")
    result = adapter.get_directory(page=1, limit=2)
    assert result["catalogue_count"] == 2
    assert result["total"] == 2
    assert result["live_verified"] is False
    assert result["coins"][0]["id"] == "bitcoin"
    assert result["coins"][0]["price_usd"] == 67000
    assert result["coins"][0]["data_status"] == "aggregated_price"
    assert result["coins"][0]["live_verified"] is False
    assert len(calls) == 2
    assert "simple/price" in calls[1]


def test_directory_search_matches_symbol_name_and_id():
    adapter = CoinGeckoAdapter(
        http_get=lambda url, timeout: json.dumps([
            {"id": "bitcoin", "symbol": "btc", "name": "Bitcoin"},
            {"id": "wrapped-bitcoin", "symbol": "wbtc", "name": "Wrapped Bitcoin"},
            {"id": "ethereum", "symbol": "eth", "name": "Ethereum"},
        ] if "coins/list" in url else {}).encode(),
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
