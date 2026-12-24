import json

from app.exchanges.coinlore_mcp import CoinLoreMCPAdapter


def _mcp_response(data):
    return {
        "jsonrpc": "2.0",
        "id": 1,
        "result": {
            "structuredContent": data,
            "content": [{"type": "text", "text": json.dumps(data)}],
        },
    }


def test_coinlore_mcp_research_returns_structured_report_and_caches():
    calls = []
    def http_post(url, payload, headers, timeout):
        calls.append((url, payload, headers, timeout))
        data = {
            "coin": {"id": "90", "name": "Bitcoin"},
            "summary": "Bitcoin research summary",
            "facts": {"support": 64000, "resistance": 68000},
            "news": [{"title": "Bitcoin headline", "url": "https://example.com/news"}],
            "meta": {"observed_at": "2026-12-24T20:00:00Z"},
        }
        return 200, {"Content-Type": "application/json"}, json.dumps(_mcp_response(data)).encode()

    adapter = CoinLoreMCPAdapter(http_post=http_post, sleeper=lambda _delay: None)
    section = adapter.get_research("90")
    assert section["status"] == "available"
    assert section["data"]["facts"]["support"] == 64000
    assert section["data"]["news"][0]["title"] == "Bitcoin headline"
    assert section["data"]["support_resistance_daily"]["facts"]["support"] == 64000
    assert section["data"]["support_resistance_weekly"]["facts"]["support"] == 64000
    assert section["data"]["technical_analysis"]["facts"]["support"] == 64000
    assert section["data"]["forecast_detail"]["facts"]["support"] == 64000
    assert section["data"]["news_detail"]["news"][0]["title"] == "Bitcoin headline"
    assert section["data"]["tool_status"]["research_coin"]["status"] == "available"
    assert section["source_timestamp"] == "2026-12-24T20:00:00Z"
    assert len(calls) == 6
    assert calls[0][0] == "https://mcp.coinlore.com/mcp"
    assert [call[1]["params"]["name"] for call in calls] == [
        "research_coin", "get_support_resistance", "get_support_resistance",
        "get_technical_analysis", "get_price_forecast", "get_coin_news",
    ]
    assert calls[0][1]["params"]["arguments"]["include_news"] is True
    assert calls[0][1]["params"]["arguments"]["correlate_with"] == [
        "bitcoin", "ethereum", "solana", "binance-coin"
    ]
    assert calls[0][2]["MCP-Protocol-Version"] == "2026-07-28"
    assert calls[0][2]["Mcp-Method"] == "tools/call"
    assert calls[0][2]["Mcp-Name"] == "research_coin"
    assert "Authorization" not in calls[0][2]

    cached = adapter.get_research("90")
    assert cached["cache_status"] == "cached"
    assert len(calls) == 6


def test_coinlore_mcp_research_parses_streamable_http_sse_response():
    data = {"summary": "SSE research", "facts": {"rsi": 52}}
    body = ("event: message\ndata: " + json.dumps(_mcp_response(data)) + "\n\n").encode()
    adapter = CoinLoreMCPAdapter(
        http_post=lambda *_args: (200, {"Content-Type": "text/event-stream"}, body),
        sleeper=lambda _delay: None,
    )
    section = adapter.get_research("90")
    assert section["status"] == "available"
    assert section["data"]["summary"] == "SSE research"


def test_coinlore_mcp_research_honors_retry_after_and_stops_after_429():
    calls = []
    delays = []
    def http_post(url, payload, headers, timeout):
        calls.append(payload["params"]["arguments"]["coin"])
        if len(calls) == 1:
            return 429, {"Retry-After": "5"}, b""
        return 200, {"Content-Type": "application/json"}, json.dumps(
            _mcp_response({"summary": "available", "meta": {}})
        ).encode()

    adapter = CoinLoreMCPAdapter(http_post=http_post, sleeper=lambda delay: delays.append(delay))
    failed = adapter.get_research("90")
    assert failed["status"] == "unavailable"
    assert failed["upstream_status"] == 429
    assert failed["tool_status"]["support_resistance_daily"]["status"] == "not_requested"
    recovered = adapter.get_research("80")
    assert recovered["status"] == "available"
    assert calls == ["90"] + ["80"] * 6
    assert max(delays) >= 4.9


def test_coinlore_mcp_research_rejects_non_numeric_provider_ids_without_network():
    calls = []
    adapter = CoinLoreMCPAdapter(http_post=lambda *args: calls.append(args))
    result = adapter.get_research("../90")
    assert result["status"] == "unavailable"
    assert calls == []


def test_coinlore_mcp_partial_report_is_labelled_and_short_cached():
    calls = []
    def http_post(url, payload, headers, timeout):
        calls.append(payload["params"]["name"])
        if len(calls) == 2:
            return 429, {"Retry-After": "5"}, b""
        data = {"summary": "Partial research", "facts": {"rsi": 50}, "meta": {}}
        return 200, {"Content-Type": "application/json"}, json.dumps(_mcp_response(data)).encode()

    adapter = CoinLoreMCPAdapter(http_post=http_post, sleeper=lambda _delay: None)
    section = adapter.get_research("90")
    assert section["status"] == "partial"
    assert section["cache_ttl_seconds"] == 0
    assert section["data"]["unavailable_tools"][0] == "support_resistance_daily"
    assert section["data"]["tool_status"]["support_resistance_weekly"]["status"] == "not_requested"
    recovered = adapter.get_research("90")
    assert recovered["status"] == "available"
    assert len(calls) == 8


def test_coinlore_mcp_cache_evicts_old_profiles_at_capacity():
    def http_post(url, payload, headers, timeout):
        data = {"summary": "cached", "facts": {}, "meta": {}}
        return 200, {"Content-Type": "application/json"}, json.dumps(_mcp_response(data)).encode()

    adapter = CoinLoreMCPAdapter(http_post=http_post, sleeper=lambda _delay: None)
    adapter.max_cached_assets = 2
    for coin_id in ("90", "80", "48543"):
        assert adapter.get_research(coin_id)["status"] == "available"
    assert list(adapter._cache.keys()) == ["80", "48543"]


def test_coinlore_mcp_non_rate_limited_partial_report_uses_short_cache():
    calls = []
    def http_post(url, payload, headers, timeout):
        calls.append(payload["params"]["name"])
        if len(calls) == 2:
            return 404, {"Content-Type": "application/json"}, json.dumps({
                "jsonrpc": "2.0", "id": 1,
                "error": {"code": -32601, "message": "No weekly levels for this coin"},
            }).encode()
        data = {"summary": "Partial but useful", "facts": {}, "meta": {}}
        return 200, {"Content-Type": "application/json"}, json.dumps(_mcp_response(data)).encode()

    adapter = CoinLoreMCPAdapter(http_post=http_post, sleeper=lambda _delay: None)
    section = adapter.get_research("90")
    assert section["status"] == "partial"
    assert section["cache_ttl_seconds"] == 120
    cached = adapter.get_research("90")
    assert cached["cache_status"] == "cached"
    assert len(calls) == 6
