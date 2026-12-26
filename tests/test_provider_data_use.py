import pytest

from app.exchanges.binance import BinanceSpotAdapter, ExchangeDataError
from app.provider_data_use import (
    PROVIDER_CLEARANCE_ENV,
    is_provider_cleared,
    provider_clearance_report,
)


def test_every_provider_defaults_to_not_cleared(monkeypatch):
    for env_name in PROVIDER_CLEARANCE_ENV.values():
        monkeypatch.delenv(env_name, raising=False)
    report = provider_clearance_report()
    assert set(report) == set(PROVIDER_CLEARANCE_ENV)
    assert all(item["cleared"] is False for item in report.values())
    assert all(item["state"] == "not_cleared" for item in report.values())


def test_uncleared_provider_never_calls_transport(monkeypatch):
    monkeypatch.setenv("BINANCE_SPOT_DATA_USE_CLEARED", "false")
    calls = []

    def fake_transport(url, timeout):
        calls.append(url)
        return b'{"symbol":"BTCUSDT","price":"100"}'

    adapter = BinanceSpotAdapter(http_get=fake_transport)
    with pytest.raises(ExchangeDataError) as error:
        adapter.get_price("BTCUSDT")

    assert error.value.status_code == 451
    assert calls == []


def test_explicitly_cleared_provider_can_use_fake_transport(monkeypatch):
    monkeypatch.setenv("BINANCE_SPOT_DATA_USE_CLEARED", "true")
    adapter = BinanceSpotAdapter(
        http_get=lambda url, timeout: b'{"symbol":"BTCUSDT","price":"100"}'
    )
    assert adapter.get_price("BTCUSDT")["price"] == "100"


def test_connectivity_and_data_use_are_independent(monkeypatch):
    monkeypatch.setenv("BINANCE_DATA_ACCESS_ENABLED", "true")
    monkeypatch.setenv("BINANCE_SPOT_DATA_USE_CLEARED", "false")
    assert is_provider_cleared("binance") is False
    assert __import__("os").getenv("BINANCE_DATA_ACCESS_ENABLED") == "true"


def test_api_cache_routes_are_blocked_when_provider_not_cleared(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app

    monkeypatch.setenv("COINLORE_DATA_USE_CLEARED", "false")
    with TestClient(app) as client:
        response = client.get("/api/v1/coins/top-market-cap-10000/status")
    assert response.status_code == 451
    assert response.json()["data_status"] == "blocked_by_policy"
    assert response.json()["upstream_request_made"] is False


def test_data_quality_discloses_enforced_clearance_state(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app

    monkeypatch.setenv("BYBIT_DATA_USE_CLEARED", "false")
    with TestClient(app) as client:
        response = client.get("/api/v1/data-quality")
    assert response.status_code == 200
    payload = response.json()
    assert payload["data_use_gate_enforced"] is True
    assert payload["provider_data_use"]["bybit"]["state"] == "not_cleared"


def test_coinlore_mcp_blocks_both_network_and_cached_research(monkeypatch):
    import time
    from app.exchanges.coinlore_mcp import CoinLoreMCPAdapter, CoinLoreMCPError

    monkeypatch.setenv("COINLORE_DATA_USE_CLEARED", "false")
    calls = []
    adapter = CoinLoreMCPAdapter(
        http_post=lambda *args: calls.append(args)
    )
    adapter._cache["1"] = (time.monotonic(), {"status": "available", "data": {"price": 1}})
    with pytest.raises(CoinLoreMCPError) as error:
        adapter.get_research("1")
    assert error.value.status_code == 451
    assert calls == []


def test_combined_research_requires_identity_and_exchange_clearance(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app

    monkeypatch.setenv("BINANCE_SPOT_DATA_USE_CLEARED", "true")
    monkeypatch.setenv("COINLORE_DATA_USE_CLEARED", "false")
    with TestClient(app) as client:
        response = client.get("/api/v1/coin-comparison/80/bitcoin?interval=1h")
    assert response.status_code == 451
    assert response.json()["data_status"] == "blocked_by_policy"
    assert response.json()["providers"] == ["coinlore", "binance"]


def test_data_quality_does_not_mislabel_coinlore_price_points_as_ohlcv(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app

    monkeypatch.setenv("COINLORE_DATA_USE_CLEARED", "false")
    with TestClient(app) as client:
        response = client.get("/api/v1/data-quality")
    assert response.status_code == 200
    source = next(item for item in response.json()["sources"] if item.get("provider") == "coinlore")
    assert source["data_shape"]["daily_ohlcv"] is True
    assert source["data_shape"]["intraday_ohlcv"] is False
    assert source["data_shape"]["intraday_observations_are_ohlc"] is False
    assert "not OHLCV candles" in " ".join(source["limitations"])
    assert response.json()["provider_data_use"]["coinlore"]["state"] == "not_cleared"

def test_shared_summary_cache_requires_clearance_for_every_possible_venue(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app

    monkeypatch.setenv("BINANCE_SPOT_DATA_USE_CLEARED", "true")
    monkeypatch.setenv("BYBIT_DATA_USE_CLEARED", "false")
    with TestClient(app) as client:
        response = client.get("/api/v1/research/summary/BTCUSDT?interval=1h")
    assert response.status_code == 451
    assert response.json()["providers"] == ["binance", "bybit"]
    assert response.json()["upstream_request_made"] is False


def test_futures_research_requires_futures_clearance_not_spot_clearance(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    from app.scanner_auth import create_scanner_session

    session_secret = "test-provider-clearance-session-secret-over-32-characters"
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    monkeypatch.setenv("SCANNER_SESSION_SECRET", session_secret)
    monkeypatch.setenv("SCANNER_OWNER_PASSWORD", "test-owner-password-long-enough")
    monkeypatch.setenv("BINANCE_SPOT_DATA_USE_CLEARED", "true")
    monkeypatch.setenv("BINANCE_USDM_FUTURES_DATA_USE_CLEARED", "false")
    token = create_scanner_session(secret=session_secret)
    with TestClient(app, base_url="https://testserver") as client:
        response = client.get(
            "/api/v1/research/binance-futures/BTCUSDT?interval=1h",
            headers={"Cookie": f"cldn_scanner_session={token}"},
        )
    assert response.status_code == 451
    assert response.json()["providers"] == ["binance_futures"]


def test_top_market_cap_cache_requires_both_possible_aggregators(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app

    monkeypatch.setenv("COINPAPRIKA_DATA_USE_CLEARED", "true")
    monkeypatch.setenv("COINLORE_DATA_USE_CLEARED", "false")
    with TestClient(app) as client:
        response = client.get("/api/v1/coins/top-market-cap")
    assert response.status_code == 451
    assert response.json()["providers"] == ["coinpaprika", "coinlore"]



@pytest.mark.parametrize(
    ("provider", "adapter_factory", "error_type"),
    [
        ("binance", lambda http_get: __import__("app.exchanges.binance", fromlist=["BinanceSpotAdapter"]).BinanceSpotAdapter(http_get=http_get),
         __import__("app.exchanges.binance", fromlist=["ExchangeDataError"]).ExchangeDataError),
        ("binance_futures", lambda http_get: __import__("app.exchanges.binance_futures_research", fromlist=["BinanceFuturesResearchAdapter"]).BinanceFuturesResearchAdapter(http_get=http_get),
         __import__("app.exchanges.binance_futures_research", fromlist=["BinanceFuturesResearchError"]).BinanceFuturesResearchError),
        ("bybit", lambda http_get: __import__("app.exchanges.bybit", fromlist=["BybitAdapter"]).BybitAdapter(http_get=http_get),
         __import__("app.exchanges.bybit", fromlist=["ExchangeDataError"]).ExchangeDataError),
        ("coinbase", lambda http_get: __import__("app.exchanges.coinbase", fromlist=["CoinbaseAdapter"]).CoinbaseAdapter(http_get=http_get),
         __import__("app.exchanges.coinbase", fromlist=["ExchangeDataError"]).ExchangeDataError),
        ("kraken", lambda http_get: __import__("app.exchanges.kraken", fromlist=["KrakenAdapter"]).KrakenAdapter(http_get=http_get),
         __import__("app.exchanges.kraken", fromlist=["ExchangeDataError"]).ExchangeDataError),
        ("coinpaprika", lambda http_get: __import__("app.exchanges.coinpaprika", fromlist=["CoinPaprikaAdapter"]).CoinPaprikaAdapter(http_get=http_get),
         __import__("app.exchanges.coinpaprika", fromlist=["CoinPaprikaDataError"]).CoinPaprikaDataError),
        ("coinlore", lambda http_get: __import__("app.exchanges.coinlore", fromlist=["CoinLoreAdapter"]).CoinLoreAdapter(http_get=http_get),
         __import__("app.exchanges.coinlore", fromlist=["CoinLoreDataError"]).CoinLoreDataError),
        ("coingecko", lambda http_get: __import__("app.exchanges.coingecko", fromlist=["CoinGeckoAdapter"]).CoinGeckoAdapter(http_get=http_get),
         __import__("app.exchanges.coingecko", fromlist=["CoinGeckoDataError"]).CoinGeckoDataError),
    ],
)
def test_every_provider_adapter_guards_its_injected_transport(
    monkeypatch, provider, adapter_factory, error_type
):
    from app.provider_data_use import PROVIDER_CLEARANCE_ENV

    monkeypatch.setenv(PROVIDER_CLEARANCE_ENV[provider], "false")
    calls = []
    adapter = adapter_factory(lambda url, timeout: calls.append((url, timeout)))
    with pytest.raises(error_type) as error:
        adapter._http_get("https://example.invalid/data", 1.0)
    assert error.value.status_code == 451
    assert calls == []


@pytest.mark.parametrize(
    ("provider", "prime_cache", "invoke", "error_type"),
    [
        (
            "binance_futures",
            lambda adapter, now: adapter._cache.__setitem__(
                ("BTCUSDT", "1h", 100), (now, {"status": "cached"})
            ),
            lambda adapter: adapter.get_research("BTCUSDT", interval="1h", limit=100),
            __import__("app.exchanges.binance_futures_research", fromlist=["BinanceFuturesResearchError"]).BinanceFuturesResearchError,
        ),
        (
            "coinpaprika",
            lambda adapter, now: setattr(adapter, "_cache", (now, {"coins": []})),
            lambda adapter: adapter.get_top_market_cap(limit=100),
            __import__("app.exchanges.coinpaprika", fromlist=["CoinPaprikaDataError"]).CoinPaprikaDataError,
        ),
        (
            "coinlore",
            lambda adapter, now: setattr(adapter, "_cache", (now, {"coins": []})),
            lambda adapter: adapter.get_top_market_cap(),
            __import__("app.exchanges.coinlore", fromlist=["CoinLoreDataError"]).CoinLoreDataError,
        ),
        (
            "coingecko",
            lambda adapter, now: setattr(adapter, "_top_market_cache", (now, {"coins": []})),
            lambda adapter: adapter.get_top_market_cap(),
            __import__("app.exchanges.coingecko", fromlist=["CoinGeckoDataError"]).CoinGeckoDataError,
        ),
    ],
)
def test_uncleared_provider_cannot_return_adapter_cached_data(
    monkeypatch, provider, prime_cache, invoke, error_type
):
    import time
    from app.provider_data_use import PROVIDER_CLEARANCE_ENV
    from app.exchanges.binance_futures_research import BinanceFuturesResearchAdapter
    from app.exchanges.coinpaprika import CoinPaprikaAdapter
    from app.exchanges.coinlore import CoinLoreAdapter
    from app.exchanges.coingecko import CoinGeckoAdapter

    factories = {
        "binance_futures": lambda: BinanceFuturesResearchAdapter(http_get=lambda *args: b"{}"),
        "coinpaprika": lambda: CoinPaprikaAdapter(http_get=lambda *args: b"{}"),
        "coinlore": lambda: CoinLoreAdapter(http_get=lambda *args: b"{}"),
        "coingecko": lambda: CoinGeckoAdapter(http_get=lambda *args: b"{}"),
    }
    monkeypatch.setenv(PROVIDER_CLEARANCE_ENV[provider], "false")
    adapter = factories[provider]()
    prime_cache(adapter, time.monotonic())
    with pytest.raises(error_type) as error:
        invoke(adapter)
    assert error.value.status_code == 451


def test_owner_scanner_route_is_blocked_before_provider_work_without_data_use_clearance(monkeypatch):
    import asyncio
    from starlette.requests import Request
    from starlette.responses import Response
    from app import main

    monkeypatch.setenv("BINANCE_SPOT_DATA_USE_CLEARED", "false")
    scope = {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": "2.3"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "https",
        "path": "/api/v1/scanner/scan",
        "raw_path": b"/api/v1/scanner/scan",
        "query_string": b"",
        "headers": [],
        "client": ("test-client", 12345),
        "server": ("testserver", 443),
    }
    called = False

    async def call_next(_request):
        nonlocal called
        called = True
        return Response(status_code=200)

    response = asyncio.run(main.provider_data_use_response_gate(Request(scope), call_next))
    assert response.status_code == 451
    assert response.body
    assert called is False


def test_uncleared_binance_cannot_return_cached_server_time_or_universe_snapshot(monkeypatch):
    import time
    monkeypatch.setenv("BINANCE_SPOT_DATA_USE_CLEARED", "false")
    calls = []
    adapter = BinanceSpotAdapter(http_get=lambda url, timeout: calls.append(url))
    adapter._server_time_cache_ms = 123456789
    adapter._server_time_cache_at = time.monotonic()
    adapter._universe_snapshot_cache = (time.monotonic(), {"symbol_count": 1})

    with pytest.raises(ExchangeDataError) as server_time_error:
        adapter.get_server_time_ms()
    with pytest.raises(ExchangeDataError) as snapshot_error:
        adapter.get_spot_universe_snapshot()

    assert server_time_error.value.status_code == 451
    assert snapshot_error.value.status_code == 451
    assert calls == []


def test_scanner_result_clearance_is_specific_to_the_actual_scan_venue(monkeypatch):
    from fastapi import HTTPException
    from app.main import _require_scanner_job_result_clearance

    monkeypatch.setenv("BINANCE_SPOT_DATA_USE_CLEARED", "true")
    monkeypatch.setenv("BINANCE_USDM_FUTURES_DATA_USE_CLEARED", "false")

    # Spot result access must not depend on Futures clearance.
    _require_scanner_job_result_clearance({"scanner_type": "binance_spot"})

    # Futures results remain independently default-deny.
    with pytest.raises(HTTPException) as error:
        _require_scanner_job_result_clearance({"scanner_type": "binance_usdm_futures"})
    assert error.value.status_code == 451
    assert error.value.detail["providers"] == ["binance_futures"]
    assert error.value.detail["upstream_request_made"] is False


def test_spot_scan_results_are_readable_with_spot_clearance_only(monkeypatch):
    from fastapi.testclient import TestClient
    from app import main
    from app.scanner_auth import create_scanner_session

    secret = "test-spot-result-session-secret-with-over-32-characters"
    job = {
        "scan_id": "12345678-1234-4234-8234-123456789abc",
        "state": "completed",
        "scanner_type": "spot",
    }

    class Store:
        def latest(self):
            return job

        def get(self, scan_id):
            return job if scan_id == job["scan_id"] else None

        def get_result(self, scan_id):
            return {"scanner_type": "spot", "coverage": {"complete": True}}

    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    monkeypatch.setenv("SCANNER_SESSION_SECRET", secret)
    monkeypatch.setenv("SCANNER_OWNER_PASSWORD", "test-owner-password-long-enough")
    monkeypatch.setenv("BINANCE_SPOT_DATA_USE_CLEARED", "true")
    monkeypatch.setenv("BINANCE_USDM_FUTURES_DATA_USE_CLEARED", "false")
    monkeypatch.setattr(main, "_ensure_scan_job_worker", lambda: (Store(), None))
    token = create_scanner_session(secret=secret)

    with TestClient(main.app, base_url="https://testserver") as client:
        headers = {"Cookie": f"cldn_scanner_session={token}"}
        latest = client.get("/api/v1/scanner/latest", headers=headers)
        result = client.get(f"/api/v1/scanner/scans/{job['scan_id']}/result", headers=headers)

    assert latest.status_code == 200
    assert latest.json()["scanner_type"] == "spot"
    assert result.status_code == 200
    assert result.json()["scanner_type"] == "spot"
