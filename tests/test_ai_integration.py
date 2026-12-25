"""AI snapshot and MCP tests. Exchange bytes are simulated; see fake_exchange.py."""
import pytest
from starlette.applications import Starlette
from starlette.testclient import TestClient

from app.ai_routes import build_ai_routes
from app.request_budget import GlobalRequestBudgetMiddleware
from app.security import AccessControlMiddleware
from tests.fake_exchange import make_service

TOKEN = "t" * 40
SYMBOLS = [("binance", "BTCUSDT"), ("bybit", "BTCUSDT"), ("coinbase", "BTC-USD")]


def client(**fake):
    return TestClient(Starlette(routes=build_ai_routes(make_service(**fake))))


def rpc(http, method, params=None, token=TOKEN, **headers):
    return http.post(f"/mcp/{token}", headers=headers,
                     json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}})


@pytest.mark.parametrize("exchange, symbol", SYMBOLS)
def test_fresh_data_is_live_with_completed_candles_only(exchange, symbol):
    data = make_service().snapshot(exchange, symbol, candles=20)
    assert data["status"] == "live" and data["live_verified"] is True
    assert data["last_trade"]["age_ms"] < 30_000
    assert data["candles"]["count"] == 20
    assert data["candles"]["continuous"] and data["candles"]["current"]


@pytest.mark.parametrize("exchange, symbol", SYMBOLS)
def test_old_trade_is_never_live(exchange, symbol):
    data = make_service(trade_age=600).snapshot(exchange, symbol)
    assert (data["status"], data["live_verified"]) == ("stale", False)


@pytest.mark.parametrize("fake, flag", [({"candle_lag": 5}, "current"), ({"gap": True}, "continuous")])
def test_old_or_gapped_candles_downgrade_status(fake, flag):
    data = make_service(**fake).snapshot("binance", "BTCUSDT", candles=20)
    assert data["status"] == "partial" and data["candles"][flag] is False


def test_failures_are_explicit_and_never_substituted():
    partial = make_service(fail=("candles",)).snapshot("bybit", "BTCUSDT")
    assert partial["status"] == "partial" and partial["candles"] is None
    down = make_service(fail=("trade", "candles", "time"))
    data = down.snapshot("binance", "BTCUSDT")
    assert data["status"] == "unavailable" and data["last_trade"] is None
    assert data["errors"][0]["upstream_status"] == 451


@pytest.mark.parametrize("args", [("kraken", "BTCUSDT"), ("binance", "BTC/../x"),
                                  ("binance", "BTCUSDT", "2s"), ("binance", "BTCUSDT", "1h", 9999)])
def test_invalid_input_is_rejected(args):
    with pytest.raises(ValueError):
        make_service().snapshot(*args)


def test_json_route():
    ok = client().get("/api/v1/ai/snapshot/binance/BTCUSDT")
    assert ok.status_code == 200 and ok.headers["cache-control"] == "no-store"
    assert client().get("/api/v1/ai/snapshot/binance/BTCUSDT?candles=abc").status_code == 422
    assert client(fail=("trade", "candles", "time")).get(
        "/api/v1/ai/snapshot/binance/BTCUSDT").status_code == 502


@pytest.mark.parametrize("configured", ["", "short", "t" * 40])
def test_mcp_is_closed_without_the_exact_token(monkeypatch, configured):
    monkeypatch.setenv("MCP_PATH_TOKEN", configured)
    guess = "short" if configured == "short" else "x" * 40
    assert rpc(client(), "tools/list", token=guess).status_code == 404


def test_mcp_flow(monkeypatch):
    monkeypatch.setenv("MCP_PATH_TOKEN", TOKEN)
    http = client()
    start = rpc(http, "initialize", {"protocolVersion": "2025-06-18"}).json()["result"]
    assert start["protocolVersion"] == "2025-06-18"
    assert http.post(f"/mcp/{TOKEN}", json={"jsonrpc": "2.0", "method": "notifications/initialized"}).status_code == 202
    tool, = rpc(http, "tools/list").json()["result"]["tools"]
    assert tool["annotations"]["readOnlyHint"] is True
    result = rpc(http, "tools/call", {"name": "get_market_snapshot",
                                      "arguments": {"exchange": "binance", "symbol": "BTCUSDT"}}).json()["result"]
    assert result["structuredContent"]["live_verified"] is True and not result["isError"]
    bad = rpc(http, "tools/call", {"name": "place_order", "arguments": {}}).json()
    assert bad["error"]["code"] == -32602
    assert rpc(http, "nope").json()["error"]["code"] == -32601


def test_mcp_rejects_foreign_origin_large_body_and_get(monkeypatch):
    monkeypatch.setenv("MCP_PATH_TOKEN", TOKEN)
    http = client()
    assert rpc(http, "ping", origin="https://evil.example").status_code == 403
    assert http.post(f"/mcp/{TOKEN}", content=b"x" * 20_000).status_code == 413
    assert http.get(f"/mcp/{TOKEN}").status_code == 405
    assert http.post(f"/mcp/{TOKEN}", content=b"{").json()["error"]["code"] == -32700


def test_private_mode_and_request_budget_still_apply(monkeypatch):
    monkeypatch.setenv("MCP_PATH_TOKEN", TOKEN)
    routes = build_ai_routes(make_service())
    limited = TestClient(GlobalRequestBudgetMiddleware(Starlette(routes=routes)))
    codes = [limited.get("/api/v1/ai/snapshot/binance/BTCUSDT").status_code for _ in range(31)]
    assert codes[:30] == [200] * 30 and codes[30] == 429
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setenv("APP_ACCESS_PASSWORD", "p" * 20)
    private = TestClient(AccessControlMiddleware(Starlette(routes=routes)))
    assert private.get("/api/v1/ai/snapshot/binance/BTCUSDT").status_code == 401
    assert private.get("/api/v1/ai/snapshot/binance/BTCUSDT", auth=("owner", "p" * 20)).status_code == 200
    assert rpc(private, "ping").status_code == 401


@pytest.mark.parametrize("fake", [{}, {"trade_age": 600}, {"fail": ("candles",)},
                                  {"fail": ("trade", "candles", "time")}])
def test_responses_match_the_openapi_schema(fake):
    yaml, jsonschema = pytest.importorskip("yaml"), pytest.importorskip("jsonschema")
    from pathlib import Path
    spec = yaml.safe_load((Path(__file__).parents[1] / "docs" / "openapi-ai.yaml").read_text())
    data = make_service(**fake).snapshot("binance", "BTCUSDT")
    jsonschema.validate(data, spec["components"]["schemas"]["Snapshot"])


def test_access_log_never_contains_the_token(caplog):
    import logging
    build_ai_routes(make_service())
    with caplog.at_level(logging.INFO, logger="uvicorn.access"):
        logging.getLogger("uvicorn.access").info('%s - "%s %s"', "1.2.3.4", "POST", f"/mcp/{TOKEN}")
    assert TOKEN not in caplog.text and "/mcp/[redacted]" in caplog.text
