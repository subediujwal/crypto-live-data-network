import json
from urllib.parse import parse_qs, urlparse

import pytest

from app.exchanges.coingecko import CoinGeckoAdapter, CoinGeckoDataError


def _market(id, rank):
    return {
        "id": id,
        "name": id.title(),
        "symbol": id[:3],
        "market_cap_rank": rank,
        "current_price": 100.0 + rank,
        "market_cap": 1_000_000.0 + rank,
        "total_volume": 50_000.0 + rank,
        "price_change_percentage_24h": 1.25,
        "last_updated": "2026-12-24T00:00:00.000Z",
    }


def test_directory_loads_catalogue_and_batched_market_data_with_provenance():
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
            payload = [_market("bitcoin", 1), _market("ethereum", 2)]
        return json.dumps(payload).encode()

    adapter = CoinGeckoAdapter(http_get=http_get, api_key="test-key")
    result = adapter.get_directory(page=1, limit=2)

    assert result["catalogue_count"] == 2
    assert result["total"] == 2
    assert result["live_verified"] is False
    assert result["source"].startswith("CoinGecko Demo API")
    assert result["attribution"] == "Data provided by CoinGecko"
    assert result["coins"][0]["id"] == "bitcoin"
    assert result["coins"][0]["price_usd"] == 101.0
    assert result["coins"][0]["market_cap_usd"] == 1_000_001.0
    assert result["coins"][0]["data_status"] == "aggregated_market_data"
    assert result["coins"][0]["live_verified"] is False
    assert len(calls) == 2
    assert "/coins/markets" in calls[1]


def test_directory_search_matches_symbol_name_and_id_and_keyless_mode():
    calls = []

    def http_get(url, timeout):
        calls.append(url)
        if "/coins/list" in url:
            payload = [
                {"id": "bitcoin", "symbol": "btc", "name": "Bitcoin"},
                {"id": "wrapped-bitcoin", "symbol": "wbtc", "name": "Wrapped Bitcoin"},
                {"id": "ethereum", "symbol": "eth", "name": "Ethereum"},
            ]
        else:
            payload = []
        return json.dumps(payload).encode()

    adapter = CoinGeckoAdapter(http_get=http_get, api_key="")
    result = adapter.get_directory(search="wbtc", limit=10)
    assert result["total"] == 1
    assert result["coins"][0]["id"] == "wrapped-bitcoin"
    assert result["coins"][0]["price_usd"] is None
    assert result["coins"][0]["data_status"] == "catalogue_only_or_partial_market_data"
    assert "keyless" in result["source"]
    assert len(calls) == 2


@pytest.mark.parametrize("page,limit", [(0, 50), (1, 0), (1, 101)])
def test_directory_rejects_invalid_pagination(page, limit):
    adapter = CoinGeckoAdapter(http_get=lambda *args: b"[]", api_key="test-key")
    with pytest.raises(ValueError):
        adapter.get_directory(page=page, limit=limit)


def test_directory_search_caps_ambiguous_matches_and_reports_limit():
    coins = [
        {"id": f"asset-{index}", "symbol": "abc", "name": f"ABC Asset {index}"}
        for index in range(30)
    ]

    def http_get(url, timeout):
        if "/coins/list" in url:
            return json.dumps(coins).encode()
        return json.dumps([]).encode()

    adapter = CoinGeckoAdapter(http_get=http_get, api_key="test-key")
    result = adapter.get_directory(search="abc")
    assert result["total"] == 30
    assert result["search_limited"] is True
    assert result["search_result_limit"] == 20
    assert len(result["coins"]) == 20


def test_top_market_cap_requests_100_usd_assets_and_caches():
    calls = []
    payload = [_market(f"asset-{index}", index) for index in range(1, 101)]

    def http_get(url, timeout):
        calls.append(url)
        params = parse_qs(urlparse(url).query)
        assert params["order"] == ["market_cap_desc"]
        assert params["vs_currency"] == ["usd"]
        assert params["per_page"] == ["100"]
        assert params["price_change_percentage"] == ["24h"]
        return json.dumps(payload).encode()

    adapter = CoinGeckoAdapter(http_get=http_get, api_key="test-key")
    first = adapter.get_top_market_cap()
    second = adapter.get_top_market_cap()
    assert len(calls) == 1
    assert first["cache_status"] == "fresh"
    assert second["cache_status"] == "cached"
    assert len(first["coins"]) == 100
    assert [row["market_cap_rank"] for row in first["coins"]] == list(range(1, 101))
    assert first["coins"][0]["symbol"] == "ASS"
    assert first["coins"][0]["live_verified"] is False


def test_top_market_cap_marks_missing_quote_fields_as_partial():
    payload = [_market(f"asset-{index}", index) for index in range(1, 101)]
    payload[0]["current_price"] = None
    payload[0]["total_volume"] = None

    adapter = CoinGeckoAdapter(
        http_get=lambda *args: json.dumps(payload).encode(),
        api_key="test-key",
    )
    result = adapter.get_top_market_cap()

    assert result["data_status"] == "partial_aggregated_not_exchange_specific"
    assert result["rows_with_missing_fields"] == 1
    assert result["coins"][0]["data_status"] == "partial_aggregated_market_data"
    assert result["coins"][0]["missing_fields"] == ["price_usd", "volume_24h_usd"]
    assert result["coins"][0]["price_usd"] is None


def test_top_market_cap_rejects_malformed_rows_instead_of_returning_short_list():
    payload = [_market(f"asset-{index}", index) for index in range(1, 101)]
    payload[0] = {"id": "asset-1", "name": None, "symbol": "a1"}

    adapter = CoinGeckoAdapter(
        http_get=lambda *args: json.dumps(payload).encode(),
        api_key="test-key",
    )
    with pytest.raises(CoinGeckoDataError, match="incomplete or malformed"):
        adapter.get_top_market_cap()


def test_top_market_cap_rejects_incomplete_provider_batch():
    adapter = CoinGeckoAdapter(http_get=lambda *args: json.dumps([_market("bitcoin", 1)]).encode(), api_key="test-key")
    with pytest.raises(CoinGeckoDataError, match="incomplete market-cap"):
        adapter.get_top_market_cap()


def test_coin_research_returns_attributed_profile_and_daily_ohlc():
    calls = []

    def http_get(url, timeout):
        calls.append(url)
        if "/ohlc" in url:
            return json.dumps([
                [1798156800000, 100, 110, 95, 105],
                [1798243200000, 105, 115, 100, 112],
            ]).encode()
        return json.dumps({
            "id": "bitcoin",
            "name": "Bitcoin",
            "symbol": "btc",
            "description": {"en": "Bitcoin description"},
            "categories": ["Cryptocurrency"],
            "image": {"large": "https://assets.coingecko.com/coins/images/1/large/bitcoin.png"},
            "links": {"homepage": ["https://bitcoin.org"], "whitepaper": "https://bitcoin.org/bitcoin.pdf"},
            "market_data": {
                "current_price": {"usd": 100000},
                "market_cap": {"usd": 2_000_000_000},
                "total_volume": {"usd": 50_000_000},
                "price_change_percentage_24h": 2.5,
                "circulating_supply": 19_000_000,
                "total_supply": 21_000_000,
                "max_supply": 21_000_000,
                "last_updated": "2026-12-24T00:00:00.000Z",
            },
            "last_updated": "2026-12-24T00:00:00.000Z",
            "market_cap_rank": 1,
        }).encode()

    adapter = CoinGeckoAdapter(http_get=http_get, api_key="test-key")
    result = adapter.get_coin_research("bitcoin")
    assert result["asset_id"] == "bitcoin"
    assert result["attribution"] == "Data provided by CoinGecko"
    assert result["sections"]["quote"]["data"]["price_usd"] == 100000
    assert result["sections"]["history"]["status"] == "available"
    assert len(result["sections"]["history"]["data"]) == 2
    assert result["sections"]["history"]["data"][0]["volume"] is None
    assert result["sections"]["markets"]["status"] == "unavailable"
    assert result["sections"]["liquidity"]["status"] == "unavailable"
    assert result["sections"]["news"]["status"] == "unavailable"
    assert "markets" in result["unavailable"]
    assert len(result["sections"]) == 12
    assert len(calls) == 2
    assert result["live_verified"] is False


def test_coin_research_rejects_non_slug_ids():
    adapter = CoinGeckoAdapter(http_get=lambda *args: b"{}", api_key="test-key")
    with pytest.raises(ValueError):
        adapter.get_coin_research("90/../../bitcoin")


def test_provider_rate_limit_error_preserves_retry_after():
    def http_get(url, timeout):
        raise CoinGeckoDataError("rate limited", status_code=429, retry_after="60")

    adapter = CoinGeckoAdapter(http_get=http_get, api_key="test-key")
    with pytest.raises(CoinGeckoDataError) as exc:
        adapter.get_directory()
    assert exc.value.status_code == 429
    assert exc.value.retry_after == "60"


def test_directory_marks_market_data_unavailable_when_provider_returns_no_market_rows():
    def http_get(url, timeout):
        if "/coins/list" in url:
            return json.dumps([{"id": "unlisted-asset", "symbol": "uax", "name": "Unlisted Asset"}]).encode()
        return json.dumps([]).encode()

    result = CoinGeckoAdapter(http_get=http_get, api_key="test-key").get_directory()

    assert result["price_data_status"] == "unavailable"
    assert result["price_data_error"]
    assert result["rows_with_missing_market_fields"] == 1
    assert result["coins"][0]["price_usd"] is None
    assert result["coins"][0]["live_verified"] is False


def test_directory_marks_partial_market_batch_instead_of_claiming_complete_data():
    def http_get(url, timeout):
        if "/coins/list" in url:
            return json.dumps([
                {"id": "bitcoin", "symbol": "btc", "name": "Bitcoin"},
                {"id": "new-asset", "symbol": "new", "name": "New Asset"},
            ]).encode()
        return json.dumps([_market("bitcoin", 1)]).encode()

    result = CoinGeckoAdapter(http_get=http_get, api_key="test-key").get_directory(limit=2)

    assert result["price_data_status"] == "partial"
    assert "every asset" in result["price_data_error"]
    assert result["rows_with_missing_market_fields"] == 1
    assert result["coins"][0]["price_usd"] is not None
    assert result["coins"][1]["price_usd"] is None


def test_coin_research_marks_partial_quote_and_lists_missing_fields():
    def http_get(url, timeout):
        if "/ohlc" in url:
            return json.dumps([]).encode()
        return json.dumps({
            "id": "bitcoin",
            "name": "Bitcoin",
            "symbol": "btc",
            "description": {"en": "Bitcoin description"},
            "categories": ["Cryptocurrency"],
            "image": {"large": "https://assets.coingecko.com/coins/images/1/large/bitcoin.png"},
            "links": {"homepage": ["https://bitcoin.org"]},
            "market_data": {
                "current_price": {"usd": 100000},
                "market_cap": {"usd": None},
                "total_volume": {"usd": 50000000},
                "price_change_percentage_24h": None,
                "circulating_supply": 19000000,
            },
            "last_updated": "2026-12-24T00:00:00.000Z",
            "market_cap_rank": 1,
        }).encode()

    result = CoinGeckoAdapter(http_get=http_get, api_key="test-key").get_coin_research("bitcoin")

    assert result["sections"]["quote"]["status"] == "partial"
    assert result["sections"]["quote"]["data"]["missing_fields"] == ["market_cap_usd", "percent_change_24h"]
    assert "quote" in result["partial_sections"]
    assert "quote" in result["available_sections"]
    assert result["data_status"] == "partial_aggregated_not_exchange_specific"
