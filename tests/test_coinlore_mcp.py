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
    assert section["source_timestamp"] == "2026-12-24T20:00:00Z"
    assert len(calls) == 1
    assert calls[0][0] == "https://mcp.coinlore.com/mcp"
    assert calls[0][1]["params"]["name"] == "research_coin"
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
    assert len(calls) == 1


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
    recovered = adapter.get_research("80")
    assert recovered["status"] == "available"
    assert calls == ["90", "80"]
    assert max(delays) >= 4.9


def test_coinlore_mcp_research_rejects_non_numeric_provider_ids_without_network():
    calls = []
    adapter = CoinLoreMCPAdapter(http_post=lambda *args: calls.append(args))
    result = adapter.get_research("../90")
    assert result["status"] == "unavailable"
    assert calls == []
