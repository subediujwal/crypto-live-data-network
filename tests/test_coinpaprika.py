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



def test_market_movers_rank_by_provider_24h_change_and_exclude_stablecoins_and_bad_rows():
    from datetime import datetime, timezone
    now = int(datetime.now(timezone.utc).timestamp())
    payload = []
    for index in range(1, 16):
        row = _ticker(index, (100 - index) * 1000)
        row["last_updated"] = now
        row["quotes"]["USD"]["percent_change_24h"] = float(index - 8)
        payload.append(row)
    stable = _ticker(20, 5000)
    stable.update({"id": "stable-usdt", "name": "Tether", "symbol": "USDT", "last_updated": now})
    payload.append(stable)
    duplicate_a = _ticker(21, 4000)
    duplicate_b = _ticker(22, 3000)
    duplicate_a.update({"id": "duplicate-a", "symbol": "DUP", "last_updated": now})
    duplicate_b.update({"id": "duplicate-b", "symbol": "DUP", "last_updated": now})
    payload.extend([duplicate_a, duplicate_b])
    bad_price = _ticker(23, 2000)
    bad_price.update({"last_updated": now})
    bad_price["quotes"]["USD"]["price"] = 0
    payload.append(bad_price)
    stale = _ticker(24, 1000)
    stale["last_updated"] = now - 16 * 60
    payload.append(stale)

    adapter = CoinPaprikaAdapter(http_get=lambda url, timeout: json.dumps(payload).encode())
    result = adapter.get_top_market_movers()

    assert [row["change_24h_pct"] for row in result["gainers"]] == [7, 6, 5, 4, 3, 2, 1]
    assert [row["change_24h_pct"] for row in result["losers"]] == [-7, -6, -5, -4, -3, -2, -1]
    assert all(row["price_usd"] > 0 and row["freshness"] == "fresh" for row in result["gainers"] + result["losers"])
    assert result["excluded_counts"]["stablecoin"] == 1
    assert result["excluded_counts"]["ambiguous_symbol"] == 2
    assert result["excluded_counts"]["missing_or_invalid"] == 1
    assert result["excluded_counts"]["stale_or_unknown_timestamp"] == 1
    assert result["live_verified"] is False


def test_market_movers_deduplicate_ids_and_cache_provider_response():
    from datetime import datetime, timezone
    now = int(datetime.now(timezone.utc).timestamp())
    row = _ticker(1, 1000)
    row["last_updated"] = now
    duplicate = dict(row)
    calls = []
    adapter = CoinPaprikaAdapter(
        http_get=lambda url, timeout: calls.append(url) or json.dumps([row, duplicate]).encode()
    )
    first = adapter.get_top_market_movers()
    second = adapter.get_top_market_movers()
    assert len(calls) == 1
    assert first["excluded_counts"]["duplicate_id"] == 1
    assert second["cache_status"] == "cached"
    assert second["gainers"] == first["gainers"]


def test_market_movers_returns_empty_lists_when_no_assets_are_eligible():
    payload = [_ticker(1, 1000)]
    payload[0]["last_updated"] = 1
    adapter = CoinPaprikaAdapter(http_get=lambda url, timeout: json.dumps(payload).encode())
    result = adapter.get_top_market_movers()
    assert result["gainers"] == []
    assert result["losers"] == []
    assert result["eligible_asset_count"] == 0


def test_market_movers_rejects_malformed_or_non_list_payload():
    for payload in (b"not-json", json.dumps({"coins": []}).encode()):
        adapter = CoinPaprikaAdapter(http_get=lambda url, timeout, body=payload: body)
        with pytest.raises(CoinPaprikaDataError):
            adapter.get_top_market_movers()
