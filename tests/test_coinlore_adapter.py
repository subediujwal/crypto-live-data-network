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


def test_top_10000_keeps_named_assets_when_quote_fields_are_missing():
    def http_get(url, timeout):
        start = int(url.split("start=")[1].split("&")[0])
        page = payload_for(start)
        if start == 0:
            page["data"][0]["price_usd"] = None
            page["data"][0]["market_cap_usd"] = None
            page["data"][1]["price_usd"] = None
            page["data"][1]["volume_24h_usd"] = ""
        return json.dumps(page).encode()

    result = CoinLoreAdapter(
        http_get=http_get, sleeper=lambda _delay: None
    ).get_top_market_cap()

    assert len(result["coins"]) == 10000
    assert result["coins"][0]["name"] == "Asset 1"
    assert result["coins"][0]["price_usd"] is None
    assert result["coins"][0]["market_cap_usd"] is None
    assert result["coins"][0]["data_status"] == "partial_market_data"
    assert set(result["coins"][0]["missing_fields"]) >= {"price", "market_cap"}
    assert result["coins"][1]["name"] == "Asset 2"
    assert result["coins"][1]["price_usd"] is None
    assert result["coins"][1]["market_cap_usd"] == 999998
    assert result["coins"][1]["volume_24h_usd"] is None
    assert "volume_24h" in result["coins"][1]["missing_fields"]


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


def test_background_refresh_exposes_first_validated_page_before_all_pages_finish():
    second_page_started = threading.Event()
    release_second_page = threading.Event()

    def http_get(url, timeout):
        start = int(url.split("start=")[1].split("&")[0])
        if start == 100:
            second_page_started.set()
            assert release_second_page.wait(timeout=2)
        return json.dumps(payload_for(start)).encode()

    adapter = CoinLoreAdapter(http_get=http_get, sleeper=lambda _delay: None)
    adapter.start_background_refresh()
    assert second_page_started.wait(timeout=1)

    status = adapter.refresh_status()
    assert status["status"] == "refreshing"
    assert status["pages_completed"] == 1
    assert status["partial_snapshot"]["partial"] is True
    assert status["partial_snapshot"]["partial_count"] == 100
    assert len(status["partial_snapshot"]["coins"]) == 100
    assert status["partial_snapshot"]["coins"][0]["name"] == "Asset 1"

    release_second_page.set()
    deadline = time.monotonic() + 3
    while adapter.refresh_status()["status"] == "refreshing" and time.monotonic() < deadline:
        time.sleep(0.01)
    assert adapter.refresh_status()["status"] == "ready"


def test_background_refresh_retains_validated_names_if_a_later_page_fails():
    def http_get(url, timeout):
        start = int(url.split("start=")[1].split("&")[0])
        if start == 100:
            raise CoinLoreDataError("simulated second-page provider failure")
        return json.dumps(payload_for(start)).encode()

    adapter = CoinLoreAdapter(http_get=http_get, sleeper=lambda _delay: None)
    adapter.start_background_refresh()
    deadline = time.monotonic() + 2
    status = adapter.refresh_status()
    while status["status"] == "refreshing" and time.monotonic() < deadline:
        time.sleep(0.01)
        status = adapter.refresh_status()

    assert status["status"] == "failed"
    assert status["pages_completed"] == 1
    assert status["partial_snapshot"]["partial_count"] == 100
    assert status["partial_snapshot"]["coins"][0]["name"] == "Asset 1"
    assert status["partial_snapshot"]["coins"][-1]["name"] == "Asset 100"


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


def test_keyless_coin_directory_paginates_assets_and_batches_quotes():
    calls = []
    assets = [
        {"id": str(i), "name": f"Coin {i}", "symbol": f"C{i}", "nameid": f"coin-{i}", "rank": i}
        for i in range(1, 4)
    ]

    def http_get(url, timeout):
        calls.append(url)
        if url.endswith("/assets/"):
            return json.dumps({"data": assets}).encode()
        assert "/ticker/?" in url
        assert "id=1%2C2" in url
        return json.dumps({
            "data": [
                {"id": "1", "price_usd": "10.5", "market_cap_usd": "1000",
                 "volume_24h_usd": "50", "percent_change_24h": "2.5"},
                {"id": "2", "price_usd": "0.25", "market_cap_usd": "500",
                 "volume_24h_usd": "25", "percent_change_24h": "-1.0"},
            ],
            "meta": {"synced_at": "2026-12-24T20:00:00Z"},
        }).encode()

    adapter = CoinLoreAdapter(http_get=http_get, sleeper=lambda _delay: None)
    result = adapter.get_directory(page=1, limit=2)
    assert len(calls) == 2
    assert result["catalogue_count"] == 3
    assert result["total"] == 3 and result["pages"] == 2
    assert result["source"].startswith("CoinLore")
    assert result["coins"][0]["id"] == "1"
    assert result["coins"][0]["market_cap_rank"] == 1
    assert result["coins"][0]["price_usd"] == 10.5
    assert result["coins"][0]["change_24h_pct"] == 2.5
    assert result["coins"][0]["source_timestamp"] == "2026-12-24T20:00:00Z"
    assert result["coins"][0]["live_verified"] is False

    cached = adapter.get_directory(page=1, limit=2)
    assert len(calls) == 2
    assert cached["catalogue_cache_status"] == "cached"
    assert cached["coins"][1]["price_usd"] == 0.25


def test_keyless_coin_directory_search_uses_coinlore_search_and_caps_at_20():
    calls = []

    def http_get(url, timeout):
        calls.append(url)
        assert "/search/?" in url
        assert "q=solana" in url
        assert "include=market" in url
        return json.dumps({
            "data": [{
                "id": "48543", "name": "Solana", "symbol": "SOL",
                "nameid": "solana", "rank": 5, "price_usd": "150",
                "percent_change_24h": "3.2", "market_cap_usd": "70000000000",
            }],
            "meta": {"synced_at": "2026-12-24T20:01:00Z"},
        }).encode()

    adapter = CoinLoreAdapter(http_get=http_get, sleeper=lambda _delay: None)
    result = adapter.get_directory(search="solana", page=1, limit=50)
    assert len(calls) == 1
    assert result["search_limited"] is True
    assert result["search_result_limit"] == 20
    assert result["catalogue_count"] is None
    assert result["coins"][0]["id"] == "48543"
    assert result["coins"][0]["price_usd"] == 150.0
    assert result["coins"][0]["change_24h_pct"] == 3.2
    assert result["coins"][0]["source_timestamp"] == "2026-12-24T20:01:00Z"
    assert result["live_verified"] is False
    assert adapter.get_directory(search="SOLANA")["cache_status"] == "cached"
    assert len(calls) == 1

    with pytest.raises(ValueError, match="one page"):
        adapter.get_directory(search="solana", page=2)


def test_keyless_coin_directory_keeps_assets_visible_when_quote_endpoint_is_unavailable():
    def http_get(url, timeout):
        if url.endswith("/assets/"):
            return json.dumps({"data": [
                {"id": "90", "name": "Bitcoin", "symbol": "BTC", "nameid": "bitcoin", "rank": 1}
            ]}).encode()
        raise CoinLoreDataError("CoinLore temporarily unavailable", status_code=503, retry_after="5")

    adapter = CoinLoreAdapter(http_get=http_get, sleeper=lambda _delay: None)
    result = adapter.get_directory()
    assert len(result["coins"]) == 1
    assert result["coins"][0]["name"] == "Bitcoin"
    assert result["coins"][0]["price_usd"] is None
    assert result["coins"][0]["data_status"] == "price_unavailable"
    assert result["price_data_status"] == "price_unavailable"
    assert result["price_error"]["upstream_status"] == 503
    assert result["live_verified"] is False


def test_keyless_coin_directory_accepts_integer_ids_and_v2_quote_field_names():
    def http_get(url, timeout):
        if url.endswith("/assets/"):
            return json.dumps({"data": [
                {"id": 90, "name": "Bitcoin", "symbol": "BTC", "nameid": "bitcoin", "rank": 1}
            ]}).encode()
        assert "/ticker/?" in url
        return json.dumps({
            "data": [{
                "id": 90, "price": "67000", "market_cap": "1300000000000",
                "volume_24h": "20000000000", "percent_change_24h": "1.5",
            }],
            "meta": {"synced_at": "2026-12-24T20:00:00Z"},
        }).encode()

    adapter = CoinLoreAdapter(http_get=http_get, sleeper=lambda _delay: None)
    result = adapter.get_directory(page=1, limit=1)

    assert result["coins"][0]["id"] == "90"
    assert result["coins"][0]["price_usd"] == 67000.0
    assert result["coins"][0]["market_cap_usd"] == 1300000000000.0
    assert result["coins"][0]["volume_24h_usd"] == 20000000000.0
    assert result["coins"][0]["change_24h_pct"] == 1.5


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


def test_top_10000_exposes_page_timestamp_consistency_and_collection_window():
    def http_get(url, timeout):
        start = int(url.split("start=")[1].split("&")[0])
        page = payload_for(start)
        if start == 100:
            page["meta"]["synced_at"] = "2026-12-24T20:05:00Z"
        return json.dumps(page).encode()

    result = CoinLoreAdapter(
        http_get=http_get, sleeper=lambda _delay: None
    ).get_top_market_cap()

    assert result["provider_timestamp_consistency"] == "mixed_provider_snapshots"
    assert result["provider_timestamp"] == "2026-12-24T20:00:00Z"
    assert len(result["provider_page_timestamps"]) == 100
    assert result["provider_page_timestamps"][0]["source_timestamp"] == "2026-12-24T20:00:00Z"
    assert result["provider_page_timestamps"][1]["source_timestamp"] == "2026-12-24T20:05:00Z"
    assert result["collection_started_at"] <= result["collection_finished_at"]
    assert result["coins"][100]["source_timestamp"] == "2026-12-24T20:05:00Z"


def test_top_10000_marks_missing_page_timestamps_as_incomplete():
    def http_get(url, timeout):
        start = int(url.split("start=")[1].split("&")[0])
        page = payload_for(start)
        if start == 0:
            page["meta"]["synced_at"] = None
        return json.dumps(page).encode()

    result = CoinLoreAdapter(
        http_get=http_get, sleeper=lambda _delay: None
    ).get_top_market_cap()

    assert result["provider_timestamp_consistency"] == "incomplete_provider_timestamps"
    assert result["provider_page_timestamps"][0]["source_timestamp"] is None
    assert len(result["provider_page_timestamps"]) == 100


def test_top_10000_rejects_non_string_provider_timestamps():
    def http_get(url, timeout):
        start = int(url.split("start=")[1].split("&")[0])
        page = payload_for(start)
        if start == 0:
            page["meta"]["synced_at"] = {"unexpected": "object"}
        return json.dumps(page).encode()

    with pytest.raises(CoinLoreDataError, match="invalid synced_at timestamp"):
        CoinLoreAdapter(
            http_get=http_get, sleeper=lambda _delay: None
        ).get_top_market_cap()


def test_coin_directory_search_sanitizes_malformed_optional_quotes_and_timestamp():
    def http_get(url, timeout):
        return json.dumps({
            "data": [{
                "id": "48543", "name": "Solana", "symbol": "SOL", "rank": "5",
                "price_usd": "NaN", "market_cap_usd": "70000000000",
                "volume_24h_usd": "not-a-number", "percent_change_24h": True,
            }],
            "meta": {"synced_at": "not-a-timestamp"},
        }).encode()

    result = CoinLoreAdapter(http_get=http_get, sleeper=lambda _delay: None).get_directory(search="solana")
    coin = result["coins"][0]
    assert coin["price_usd"] is None
    assert coin["market_cap_usd"] == 70000000000.0
    assert coin["volume_24h_usd"] is None
    assert coin["change_24h_pct"] is None
    assert coin["source_timestamp"] is None
    assert coin["market_cap_rank"] is None
    assert coin["data_status"] == "partial_market_data"
    assert {"price", "volume_24h", "change_24h"} <= set(coin["missing_fields"])


def test_coin_directory_batch_quotes_sanitizes_invalid_optional_values():
    def http_get(url, timeout):
        if url.endswith("/assets/"):
            return json.dumps({"data": [
                {"id": "90", "name": "Bitcoin", "symbol": "BTC", "rank": 1}
            ]}).encode()
        return json.dumps({
            "data": [{
                "id": "90", "price_usd": "Infinity", "market_cap_usd": "1000",
                "volume_24h_usd": "bad", "percent_change_24h": "NaN",
            }],
            "meta": {"synced_at": "invalid"},
        }).encode()

    result = CoinLoreAdapter(http_get=http_get, sleeper=lambda _delay: None).get_directory(limit=1)
    coin = result["coins"][0]
    assert coin["price_usd"] is None
    assert coin["market_cap_usd"] == 1000.0
    assert coin["volume_24h_usd"] is None
    assert coin["change_24h_pct"] is None
    assert coin["source_timestamp"] is None
    assert coin["data_status"] == "partial_market_data"
    assert {"price", "volume_24h", "change_24h"} <= set(coin["missing_fields"])


def test_failed_top_10000_refresh_retry_observes_cooldown():
    adapter = CoinLoreAdapter(http_get=lambda _url, _timeout: b"{}")
    adapter._refresh_status = "failed"
    adapter._refresh_error = "previous provider failure"
    adapter._last_refresh_failure_monotonic = time.monotonic()

    status = adapter.start_background_refresh(force=True)

    assert status["status"] == "cooldown"
    assert 1 <= status["retry_after_seconds"] <= adapter.refresh_retry_cooldown_seconds
    assert adapter._refresh_status == "failed"


def test_top_10000_force_retry_does_not_bypass_a_valid_ready_cache():
    adapter = CoinLoreAdapter(http_get=lambda _url, _timeout: b"{}")
    adapter._cache = (time.monotonic(), {"received_at": "2026-12-25T00:00:00Z"})
    adapter._refresh_status = "ready"

    status = adapter.start_background_refresh(force=True)

    assert status["status"] == "ready"
    assert status["received_at"] == "2026-12-25T00:00:00Z"
    assert adapter._refresh_thread is None


def test_failed_refresh_retry_respects_longer_provider_retry_after():
    adapter = CoinLoreAdapter(http_get=lambda _url, _timeout: b"{}")
    now = time.monotonic()
    adapter._refresh_status = "failed"
    adapter._last_refresh_failure_monotonic = now
    adapter._cooldown_until = now + 600

    status = adapter.start_background_refresh(force=True)

    assert status["status"] == "cooldown"
    assert status["retry_after_seconds"] >= 600


def test_get_cached_top_market_cap_never_fetches_and_rejects_expired_snapshot():
    adapter = CoinLoreAdapter(http_get=lambda _url, _timeout: (_ for _ in ()).throw(AssertionError("unexpected provider call")))
    assert adapter.get_cached_top_market_cap() is None

    payload = {"received_at": "2026-12-25T00:00:00Z", "coins": [{"id": "90"}]}
    adapter._cache = (time.monotonic(), payload)
    cached = adapter.get_cached_top_market_cap()
    assert cached["coins"] == payload["coins"]
    assert cached["cache_status"] == "cached"
    assert cached["cache_age_seconds"] >= 0

    adapter._cache = (time.monotonic() - adapter.cache_ttl_seconds - 1, payload)
    assert adapter.get_cached_top_market_cap() is None


def test_get_cached_top_market_cap_does_not_wait_for_full_fetch_lock():
    adapter = CoinLoreAdapter(http_get=lambda _url, _timeout: b"{}")
    adapter._cache = (time.monotonic(), {"coins": [{"id": "90"}]})
    adapter._lock.acquire()
    try:
        assert adapter.get_cached_top_market_cap()["coins"] == [{"id": "90"}]
    finally:
        adapter._lock.release()


@pytest.mark.parametrize("query", ["Bitcoin", "BTC", "bitcoin"])
def test_global_coin_search_passes_name_symbol_and_slug_queries_to_coinlore(query):
    from urllib.parse import parse_qs, urlparse

    calls = []

    def http_get(url, timeout):
        calls.append(url)
        parsed = urlparse(url)
        params = parse_qs(parsed.query)
        assert parsed.path.endswith("/search/")
        assert params["q"] == [query]
        return json.dumps({
            "data": [{
                "id": "90", "name": "Bitcoin", "symbol": "BTC",
                "nameid": "bitcoin", "rank": 1, "price_usd": "67000",
            }],
            "meta": {"synced_at": "2026-12-25T00:00:00Z"},
        }).encode()

    result = CoinLoreAdapter(http_get=http_get, sleeper=lambda _delay: None).get_directory(search=query)

    assert len(calls) == 1
    assert result["search"] == query
    assert result["coins"][0]["id"] == "90"
    assert result["coins"][0]["symbol"] == "BTC"


def test_global_coin_search_resolves_numeric_provider_id_with_price_endpoint():
    from urllib.parse import parse_qs, urlparse

    calls = []

    def http_get(url, timeout):
        calls.append(url)
        parsed = urlparse(url)
        params = parse_qs(parsed.query)
        assert parsed.path.endswith("/price/")
        assert params["ids"] == ["90"]
        assert params["include"] == ["market_cap,volume_24h,change_24h"]
        return json.dumps({
            "data": {
                "90": {
                    "id": "90", "name": "Bitcoin", "symbol": "BTC", "nameid": "bitcoin",
                    "prices": {"USD": "67000"}, "market_cap": "1300000000000",
                    "volume_24h": "25000000000", "percent_change_24h": "1.25",
                }
            },
            "meta": {"synced_at": "2026-12-25T00:00:00Z", "not_found": []},
        }).encode()

    result = CoinLoreAdapter(http_get=http_get, sleeper=lambda _delay: None).get_directory(search="90")

    assert len(calls) == 1
    assert result["total"] == 1
    assert result["coins"][0]["id"] == "90"
    assert result["coins"][0]["name"] == "Bitcoin"
    assert result["coins"][0]["price_usd"] == 67000.0
    assert result["coins"][0]["market_cap_usd"] == 1300000000000.0
    assert result["coins"][0]["volume_24h_usd"] == 25000000000.0
    assert result["coins"][0]["change_24h_pct"] == 1.25


def test_global_coin_search_preserves_ambiguous_ticker_matches_in_provider_order():
    def http_get(url, timeout):
        return json.dumps({
            "data": [
                {"id": "100", "name": "One Protocol", "symbol": "ONE", "rank": 40},
                {"id": "200", "name": "Harmony", "symbol": "ONE", "rank": 150},
            ],
            "meta": {"synced_at": "2026-12-25T00:00:00Z"},
        }).encode()

    result = CoinLoreAdapter(http_get=http_get, sleeper=lambda _delay: None).get_directory(search="ONE")

    assert result["total"] == 2
    assert [coin["id"] for coin in result["coins"]] == ["100", "200"]
    assert [coin["name"] for coin in result["coins"]] == ["One Protocol", "Harmony"]


def test_global_coin_search_returns_empty_for_zero_text_matches():
    def http_get(url, timeout):
        return json.dumps({"data": [], "meta": {"synced_at": "2026-12-25T00:00:00Z"}}).encode()

    result = CoinLoreAdapter(http_get=http_get, sleeper=lambda _delay: None).get_directory(search="no-such-asset")

    assert result["total"] == 0
    assert result["coins"] == []
    assert result["price_data_status"] == "price_unavailable"
    assert result["live_verified"] is False


def test_global_coin_search_returns_empty_for_unknown_numeric_provider_id():
    def http_get(url, timeout):
        return json.dumps({
            "data": {}, "meta": {"synced_at": "2026-12-25T00:00:00Z", "not_found": ["99999999"]},
        }).encode()

    result = CoinLoreAdapter(http_get=http_get, sleeper=lambda _delay: None).get_directory(search="99999999")

    assert result["total"] == 0
    assert result["coins"] == []
    assert result["search"] == "99999999"


def test_global_coin_search_rejects_numeric_id_payload_with_mismatched_id():
    def http_get(url, timeout):
        return json.dumps({
            "data": {
                "90": {
                    "id": "91", "name": "Not Bitcoin", "symbol": "NO",
                    "prices": {"USD": "1"},
                }
            },
            "meta": {"synced_at": "2026-12-25T00:00:00Z"},
        }).encode()

    result = CoinLoreAdapter(http_get=http_get, sleeper=lambda _delay: None).get_directory(search="90")

    assert result["total"] == 0
    assert result["coins"] == []

def test_resolve_directory_identity_uses_full_asset_catalogue_not_capped_search():
    calls = []

    def http_get(url, timeout):
        calls.append(url)
        if url.endswith("/assets/"):
            return json.dumps({
                "data": [
                    {"id": "48543", "name": "Solana", "symbol": "SOL", "nameid": "solana"},
                    {"id": "999", "name": "Other Coin", "symbol": "OTHER", "nameid": "other-coin"},
                ]
            }).encode()
        if "/ticker/" in url:
            return json.dumps({
                "data": [{"id": "48543", "price_usd": "100", "market_cap_usd": "1000"}],
                "meta": {"synced_at": "2026-12-26T00:00:00Z"},
            }).encode()
        raise AssertionError(f"unexpected CoinLore URL: {url}")

    adapter = CoinLoreAdapter(http_get=http_get, sleeper=lambda _delay: None)
    result = adapter.resolve_directory_identity(symbol=" sol ", name=" Solana ")

    assert result["id"] == "48543"
    assert result["symbol"] == "SOL"
    assert result["name"] == "Solana"
    assert result["match_count"] == 1
    assert result["identity_match"] == "exact_name_symbol_in_complete_catalogue"
    assert result["catalogue_count"] == 2
    assert any(url.endswith("/assets/") for url in calls)
    assert all("/search/" not in url for url in calls)


def test_resolve_directory_identity_rejects_duplicate_exact_matches():
    def http_get(url, timeout):
        if url.endswith("/assets/"):
            return json.dumps({
                "data": [
                    {"id": "1", "name": "Duplicate Asset", "symbol": "DUP"},
                    {"id": "2", "name": "Duplicate Asset", "symbol": "DUP"},
                ]
            }).encode()
        if "/ticker/" in url:
            return json.dumps({"data": [], "meta": {"synced_at": "2026-12-26T00:00:00Z"}}).encode()
        raise AssertionError(f"unexpected CoinLore URL: {url}")

    adapter = CoinLoreAdapter(http_get=http_get, sleeper=lambda _delay: None)
    with pytest.raises(ValueError, match="Multiple CoinLore assets match"):
        adapter.resolve_directory_identity(symbol="DUP", name="Duplicate Asset")


def test_resolve_directory_identity_rejects_name_only_or_symbol_only_matches():
    def http_get(url, timeout):
        if url.endswith("/assets/"):
            return json.dumps({
                "data": [{"id": "1", "name": "Correct Name", "symbol": "RIGHT"}]
            }).encode()
        if "/ticker/" in url:
            return json.dumps({"data": [], "meta": {"synced_at": "2026-12-26T00:00:00Z"}}).encode()
        raise AssertionError(f"unexpected CoinLore URL: {url}")

    adapter = CoinLoreAdapter(http_get=http_get, sleeper=lambda _delay: None)
    with pytest.raises(ValueError, match="No CoinLore asset matches"):
        adapter.resolve_directory_identity(symbol="WRONG", name="Correct Name")



def test_get_asset_catalogue_returns_full_identity_list_without_quote_requests():
    calls = []

    def http_get(url, timeout):
        calls.append(url)
        assert url.endswith("/assets/")
        return json.dumps({
            "data": [
                {"id": "90", "name": "Bitcoin", "symbol": "BTC", "nameid": "bitcoin", "rank": 1},
                {"id": "91", "name": "Ether", "symbol": "ETH", "nameid": "ethereum", "rank": 2},
                {"id": "91", "name": "Duplicate Ether", "symbol": "ETH", "nameid": "ethereum", "rank": 3},
                {"id": None, "name": "Invalid", "symbol": "BAD"},
            ]
        }).encode()

    adapter = CoinLoreAdapter(http_get=http_get, sleeper=lambda _delay: None)
    result = adapter.get_asset_catalogue()

    assert len(calls) == 1
    assert result["catalogue_raw_count"] == 4
    assert result["catalogue_count"] == 2
    assert result["duplicate_ids"] == 1
    assert result["invalid_rows"] == 1
    assert [item["symbol"] for item in result["assets"]] == ["BTC", "ETH"]
    assert result["live_verified"] is False

    cached = adapter.get_asset_catalogue()
    assert len(calls) == 1
    assert cached["cache_status"] == "cached"
    assert cached["catalogue_count"] == 2
    assert cached["catalogue_raw_count"] == 4
    assert cached["invalid_rows"] == 1
    assert cached["duplicate_ids"] == 1


def test_get_asset_catalogue_rejects_empty_identity_lists():
    adapter = CoinLoreAdapter(
        http_get=lambda _url, _timeout: json.dumps({"data": []}).encode(),
        sleeper=lambda _delay: None,
    )
    with pytest.raises(CoinLoreDataError, match="no valid asset identities"):
        adapter.get_asset_catalogue()


def test_get_asset_catalogue_cache_preserves_raw_invalid_and_duplicate_counts():
    calls = []

    def http_get(url, timeout):
        calls.append(url)
        return json.dumps({"data": [
            {"id": "7", "name": "Example", "symbol": "EX"},
            {"id": "7", "name": "Duplicate", "symbol": "EX"},
            {"id": "8", "symbol": "MISSING_NAME"},
            None,
        ]}).encode()

    adapter = CoinLoreAdapter(http_get=http_get, sleeper=lambda _delay: None)
    fresh = adapter.get_asset_catalogue()
    cached = adapter.get_asset_catalogue()

    assert len(calls) == 1
    for result in (fresh, cached):
        assert result["catalogue_raw_count"] == 4
        assert result["catalogue_count"] == 1
        assert result["invalid_rows"] == 2
        assert result["duplicate_ids"] == 1
    assert cached["cache_status"] == "cached"


def test_get_directory_catalogue_cache_preserves_identity_quality_counts():
    calls = []

    def http_get(url, timeout):
        calls.append(url)
        if url.endswith("/assets/"):
            return json.dumps({"data": [
                {"id": "1", "name": "Alpha", "symbol": "ALP", "rank": 1},
                {"id": "1", "name": "Duplicate", "symbol": "ALP", "rank": 2},
                {"id": "2", "symbol": "BAD"},
            ]}).encode()
        assert "/ticker/?" in url
        return json.dumps({"data": [], "meta": {"synced_at": None}}).encode()

    adapter = CoinLoreAdapter(http_get=http_get, sleeper=lambda _delay: None)
    adapter.get_directory(page=1, limit=10)
    result = adapter.get_asset_catalogue()

    assert len([url for url in calls if url.endswith("/assets/")]) == 1
    assert result["catalogue_raw_count"] == 3
    assert result["catalogue_count"] == 1
    assert result["invalid_rows"] == 1
    assert result["duplicate_ids"] == 1
