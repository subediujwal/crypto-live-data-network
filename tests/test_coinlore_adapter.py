import json
import threading
import time
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime

import pytest


class FakeMCPResearch:
    def __init__(self):
        self.calls = 0
        self.cache = {}

    def get_research(self, coin_id):
        if coin_id not in self.cache:
            self.calls += 1
            self.cache[coin_id] = {
                "status": "available",
                "data": {"coin": {"id": coin_id}, "summary": "mock research"},
                "source_timestamp": None,
                "received_at": "2026-12-24T20:00:00Z",
                "cache_status": "fresh",
            }
        return dict(self.cache[coin_id])
from app.exchanges.coinlore import CoinLoreAdapter, CoinLoreDataError


def payload_for(start, *, count=100):
    rows = []
    for rank in range(start + 1, start + count + 1):
        rows.append({
            "id": str(rank), "name": f"Asset {rank}", "symbol": f"A{rank}",
            "rank": rank, "price_usd": str(2000 - rank),
            "market_cap_usd": str(1000000 - rank),
            "volume_24h_usd": "12345.5", "percent_change_24h": "1.25",
        })
    return {
        "data": rows,
        "meta": {
            "synced_at": "2026-12-24T20:00:00Z",
            "next_start": start + 100 if start < 9900 else None,
        },
    }


def test_top_10000_fetches_one_hundred_pages_normalizes_and_caches():
    calls = []

    def http_get(url, timeout):
        calls.append(url)
        start = int(url.split("start=")[1].split("&")[0])
        return json.dumps(payload_for(start)).encode()

    mcp = FakeMCPResearch()
    adapter = CoinLoreAdapter(http_get=http_get, sleeper=lambda _delay: None, mcp_adapter=mcp)
    result = adapter.get_top_market_cap()

    assert len(calls) == 100
    assert len(result["coins"]) == 10000
    assert [row["market_cap_rank"] for row in result["coins"]] == list(range(1, 10001))
    assert result["coins"][0]["name"] == "Asset 1"
    assert result["coins"][0]["source_timestamp"] == "2026-12-24T20:00:00Z"
    assert result["coins"][0]["received_at"] == result["received_at"]
    assert result["live_verified"] is False
    assert result["source"] == "CoinLore API (aggregated market data)"

    cached = adapter.get_top_market_cap()
    assert cached["cache_status"] == "cached"
    assert len(calls) == 100


def test_top_10000_rejects_incomplete_page():
    def http_get(url, timeout):
        start = int(url.split("start=")[1].split("&")[0])
        return json.dumps(payload_for(start, count=99)).encode()

    with pytest.raises(CoinLoreDataError, match="exactly 100 assets"):
        CoinLoreAdapter(http_get=http_get, sleeper=lambda _delay: None).get_top_market_cap()


def test_top_10000_rejects_non_descending_market_cap():
    def http_get(url, timeout):
        start = int(url.split("start=")[1].split("&")[0])
        page = payload_for(start)
        if start == 100:
            page["data"][0]["market_cap_usd"] = "9999999"
        return json.dumps(page).encode()

    with pytest.raises(CoinLoreDataError, match="did not descend"):
        CoinLoreAdapter(http_get=http_get, sleeper=lambda _delay: None).get_top_market_cap()


def test_top_10000_rejects_pagination_gap():
    def http_get(url, timeout):
        start = int(url.split("start=")[1].split("&")[0])
        page = payload_for(start)
        if start == 0:
            page["meta"]["next_start"] = 200
        return json.dumps(page).encode()

    with pytest.raises(CoinLoreDataError, match="pagination sequence"):
        CoinLoreAdapter(http_get=http_get).get_top_market_cap()



def test_top_10000_rejects_duplicate_provider_asset_ids():
    def http_get(url, timeout):
        start = int(url.split("start=")[1].split("&")[0])
        page = payload_for(start)
        if start == 100:
            page["data"][0]["id"] = "1"
        return json.dumps(page).encode()

    with pytest.raises(CoinLoreDataError, match="duplicate asset IDs"):
        CoinLoreAdapter(http_get=http_get, sleeper=lambda _delay: None).get_top_market_cap()



def test_top_10000_uses_ordered_position_when_provider_rank_is_null():
    def http_get(url, timeout):
        start = int(url.split("start=")[1].split("&")[0])
        page = payload_for(start)
        if start == 0:
            page["data"][0]["rank"] = None
        return json.dumps(page).encode()

    result = CoinLoreAdapter(http_get=http_get, sleeper=lambda _delay: None).get_top_market_cap()
    assert result["coins"][0]["market_cap_rank"] == 1
    assert result["coins"][0]["provider_rank"] is None
    assert result["coins"][1]["market_cap_rank"] == 2


def test_background_refresh_reports_progress_and_completes():
    started = threading.Event()
    release = threading.Event()
    calls = []

    def http_get(url, timeout):
        calls.append(url)
        if len(calls) == 1:
            started.set()
            assert release.wait(timeout=2)
        start = int(url.split("start=")[1].split("&")[0])
        return json.dumps(payload_for(start)).encode()

    adapter = CoinLoreAdapter(http_get=http_get, sleeper=lambda _delay: None)
    initial = adapter.start_background_refresh()
    assert initial["status"] == "refreshing"
    assert started.wait(timeout=1)

    progress = adapter.refresh_status()
    assert progress["status"] == "refreshing"
    assert progress["pages_completed"] == 0
    assert adapter.start_background_refresh()["status"] == "refreshing"

    release.set()
    deadline = time.monotonic() + 3
    status = adapter.refresh_status()
    while status["status"] == "refreshing" and time.monotonic() < deadline:
        time.sleep(0.01)
        status = adapter.refresh_status()

    assert status["status"] == "ready"
    assert status["pages_completed"] == 100
    assert len(calls) == 100
    assert len(adapter.get_top_market_cap()["coins"]) == 10000


def test_expired_cache_restarts_background_refresh(monkeypatch):
    adapter = CoinLoreAdapter(http_get=lambda _url, _timeout: b"{}")
    adapter._cache = (time.monotonic() - adapter.cache_ttl_seconds - 1, {})
    adapter._refresh_status = "ready"
    completed = threading.Event()

    def refresh():
        adapter._cache = (time.monotonic(), {"received_at": "2026-12-24T00:00:00Z"})
        completed.set()
        return {}

    monkeypatch.setattr(adapter, "get_top_market_cap", refresh)
    status = adapter.start_background_refresh()
    assert status["status"] in {"refreshing", "ready"}
    assert completed.wait(timeout=1)
    assert adapter.refresh_status()["status"] == "ready"


def test_coin_research_returns_twelve_sections_and_caches_each_endpoint():
    calls = []
    def http_get(url, timeout):
        calls.append(url)
        endpoint = url.split("/api/v2", 1)[1].split("?", 1)[0]
        payload = {
            "data": [{"id": "90", "name": "Bitcoin", "symbol": "BTC", "endpoint": endpoint}],
            "meta": {"synced_at": "2026-12-24T20:00:00Z"},
        }
        if endpoint == "/coin/technicals/":
            payload["meta"] = {}
            payload["updated_at"] = "2026-12-24T19:00:00Z"
        return json.dumps(payload).encode()

    mcp = FakeMCPResearch()
    adapter = CoinLoreAdapter(http_get=http_get, sleeper=lambda _delay: None, mcp_adapter=mcp)
    result = adapter.get_coin_research("90")
    assert result["asset_id"] == "90"
    assert result["data_status"] == "complete"
    assert len(result["available_sections"]) == 12
    assert set(result["sections"]) == {
        "quote", "profile", "markets", "liquidity", "social",
        "history", "intraday", "sparklines", "technicals", "performance", "forecast", "mcp_research",
    }
    assert len(calls) == 11
    assert mcp.calls == 1
    assert result["sections"]["profile"]["source_timestamp"] == "2026-12-24T20:00:00Z"
    assert result["sections"]["technicals"]["source_timestamp"] == "2026-12-24T19:00:00Z"

    cached = adapter.get_coin_research("90")
    assert len(calls) == 11
    assert mcp.calls == 1
    assert cached["sections"]["quote"]["cache_status"] == "cached"


def test_coin_research_stops_after_provider_rate_limit_and_honors_retry_after():
    calls = []
    delays = []
    def http_get(url, timeout):
        calls.append(url)
        if "/coin/info/" in url:
            raise CoinLoreDataError("CoinLore rate limited", status_code=429, retry_after="5")
        return json.dumps({"data": [{"id": "90"}], "meta": {}}).encode()

    adapter = CoinLoreAdapter(http_get=http_get, sleeper=lambda delay: delays.append(delay), mcp_adapter=FakeMCPResearch())
    result = adapter.get_coin_research("90")
    assert len(calls) == 2
    assert result["sections"]["quote"]["status"] == "available"
    assert result["sections"]["profile"]["upstream_status"] == 429
    assert result["sections"]["markets"]["status"] == "not_requested"
    assert result["data_status"] == "partial"

    adapter.get_coin_research("91")
    assert len(calls) == 4
    assert max(delays) >= 4.9


def test_coin_research_rejects_non_numeric_provider_ids():
    adapter = CoinLoreAdapter(http_get=lambda _url, _timeout: b"{}")
    with pytest.raises(CoinLoreDataError, match="numeric provider ID"):
        adapter.get_coin_research("../90")


def test_coinlore_retry_after_http_date_sets_shared_cooldown():
    future = datetime.now(timezone.utc) + timedelta(seconds=8)
    retry_after = format_datetime(future, usegmt=True)
    delays = []

    def http_get(url, timeout):
        if url.endswith("/ticker/?id=90"):
            raise CoinLoreDataError("rate limited", status_code=429, retry_after=retry_after)
        return json.dumps({"data": [{"id": "90"}], "meta": {}}).encode()

    adapter = CoinLoreAdapter(http_get=http_get, sleeper=lambda delay: delays.append(delay))
    with pytest.raises(CoinLoreDataError):
        adapter._request_json("https://api.coinlore.net/api/v2/ticker/?id=90")
    adapter._request_json("https://api.coinlore.net/api/v2/ticker/?id=91")
    assert delays and delays[0] >= 5


def test_top_10000_rejects_non_numeric_profile_ids():
    def http_get(url, timeout):
        page = payload_for(0)
        page["data"][0]["id"] = "bitcoin"
        return json.dumps(page).encode()

    with pytest.raises(CoinLoreDataError, match="incomplete asset identity"):
        CoinLoreAdapter(http_get=http_get, sleeper=lambda _delay: None).get_top_market_cap()


def test_coin_research_stops_after_transport_error_and_keeps_mcp_fallback():
    calls = []
    def http_get(url, timeout):
        calls.append(url)
        if "/coin/info/" in url:
            raise CoinLoreDataError("CoinLore connection timed out")
        return json.dumps({"data": [{"id": "90"}], "meta": {}}).encode()

    mcp = FakeMCPResearch()
    adapter = CoinLoreAdapter(http_get=http_get, sleeper=lambda _delay: None, mcp_adapter=mcp)
    result = adapter.get_coin_research("90")
    assert len(calls) == 2
    assert result["sections"]["profile"]["status"] == "unavailable"
    assert result["sections"]["markets"]["status"] == "not_requested"
    assert result["sections"]["mcp_research"]["status"] == "available"
    assert mcp.calls == 1


def test_coin_research_cache_evicts_old_assets_at_capacity():
    def http_get(url, timeout):
        start = int(url.split("start=")[1].split("&")[0]) if "start=" in url else 0
        if "/coin/" in url:
            return json.dumps({"data": [{"id": "90", "value": 1}], "meta": {}}).encode()
        return json.dumps({"data": [{"id": str(start + 1), "value": 1}], "meta": {}}).encode()

    mcp = FakeMCPResearch()
    adapter = CoinLoreAdapter(http_get=http_get, sleeper=lambda _delay: None, mcp_adapter=mcp)
    adapter.max_cached_research_assets = 2
    for coin_id in ("90", "80", "48543"):
        adapter.get_coin_research(coin_id)
    assert list(adapter._research_cache.keys()) == ["80", "48543"]
