import json
from urllib.parse import parse_qs, urlparse

import pytest

from app.exchanges.coinmarketcap import CoinMarketCapAdapter, CoinMarketCapDataError


def payload(count=1000):
    return {"data": [{
        "id": i, "name": f"Asset {i}", "symbol": f"A{i}", "cmc_rank": i,
        "last_updated": "2026-12-24T00:00:00.000Z",
        "quote": [{"price": 1000-i, "market_cap": 10000000-i,
                   "volume_24h": 500000, "percent_change_24h": 1.25,
                   "last_updated": "2026-12-24T00:00:00.000Z"}],
    } for i in range(1, count+1)], "status": {"timestamp": "2026-12-24T00:00:01Z", "credit_count": 4}}


def test_top_1000_requests_usd_market_cap_order_and_caches():
    calls = []
    def fake_http_get(url, timeout):
        calls.append(url)
        params = parse_qs(urlparse(url).query)
        assert params["start"] == ["1"]
        assert params["limit"] == ["1000"]
        assert params["convert"] == ["USD"]
        assert params["sort"] == ["market_cap"]
        assert params["sort_dir"] == ["desc"]
        return json.dumps(payload()).encode()

    adapter = CoinMarketCapAdapter(http_get=fake_http_get, api_key="test-key")
    first = adapter.get_top_market_cap()
    second = adapter.get_top_market_cap()
    assert len(calls) == 1
    assert len(first["coins"]) == 1000
    assert [row["market_cap_rank"] for row in first["coins"]] == list(range(1, 1001))
    assert first["coins"][0]["symbol"] == "A1"
    assert first["coins"][0]["live_verified"] is False
    assert first["provider_credit_count"] == 4
    assert second["cache_status"] == "cached"


def test_top_1000_requires_server_side_api_key():
    adapter = CoinMarketCapAdapter(http_get=lambda *_: b"{}", api_key="")
    with pytest.raises(CoinMarketCapDataError, match="API key") as exc:
        adapter.get_top_market_cap()
    assert exc.value.setup
    assert exc.value.status_code is None


def test_top_1000_rejects_incomplete_rankings():
    adapter = CoinMarketCapAdapter(http_get=lambda *_: json.dumps(payload(999)).encode(),
                                   api_key="test-key")
    with pytest.raises(CoinMarketCapDataError, match="exactly 1,000"):
        adapter.get_top_market_cap()
