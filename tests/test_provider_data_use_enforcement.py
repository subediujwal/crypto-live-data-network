from __future__ import annotations

import time

import pytest
from fastapi.testclient import TestClient

from app.exchanges.binance import BinanceSpotAdapter, ExchangeDataError
from app.exchanges.binance_futures_research import (
    BinanceFuturesResearchAdapter,
    BinanceFuturesResearchError,
)
from app.exchanges.coinbase import CoinbaseAdapter
from app.exchanges.bybit import BybitAdapter
from app.exchanges.kraken import KrakenAdapter
from app.exchanges.coinpaprika import CoinPaprikaAdapter, CoinPaprikaDataError
from app.exchanges.coinlore import CoinLoreAdapter, CoinLoreDataError
from app.exchanges.coinlore_mcp import CoinLoreMCPAdapter, CoinLoreMCPError
from app.exchanges.coingecko import CoinGeckoAdapter, CoinGeckoDataError
from app.provider_data_use import provider_data_use_gate_status
from app import main


def _disable_all_provider_clearance(monkeypatch):
    for name in (
        "BINANCE_SPOT_DATA_USE_CLEARED",
        "BINANCE_USDM_FUTURES_DATA_USE_CLEARED",
        "COINBASE_DATA_USE_CLEARED",
        "BYBIT_DATA_USE_CLEARED",
        "KRAKEN_DATA_USE_CLEARED",
        "COINPAPRIKA_DATA_USE_CLEARED",
        "COINLORE_DATA_USE_CLEARED",
        "COINGECKO_DATA_USE_CLEARED",
    ):
        monkeypatch.setenv(name, "false")


def test_every_provider_fails_closed_before_fake_transport(monkeypatch):
    _disable_all_provider_clearance(monkeypatch)
    calls = []

    def http_get(url, timeout):
        calls.append(url)
        return b"{}"

    def http_post(url, payload, headers, timeout):
        calls.append(url)
        return b"{}"

    cases = [
        (BinanceSpotAdapter(http_get=http_get), lambda a: a.get_price("BTCUSDT"), ExchangeDataError),
        (
            BinanceFuturesResearchAdapter(http_get=http_get),
            lambda a: a.get_research("BTCUSDT", "1h", 30),
            BinanceFuturesResearchError,
        ),
        (CoinbaseAdapter(http_get=http_get), lambda a: a.get_recent_trade("BTC-USD"), ExchangeDataError),
        (BybitAdapter(http_get=http_get), lambda a: a.get_ticker("BTCUSDT"), ExchangeDataError),
        (KrakenAdapter(http_get=http_get), lambda a: a.get_ticker("XBTUSD"), ExchangeDataError),
        (CoinPaprikaAdapter(http_get=http_get), lambda a: a.get_top_market_cap(limit=10), CoinPaprikaDataError),
        (CoinLoreAdapter(http_get=http_get), lambda a: a.get_directory(search="bitcoin"), CoinLoreDataError),
        (CoinLoreMCPAdapter(http_post=http_post), lambda a: a.get_research("90"), CoinLoreMCPError),
        (CoinGeckoAdapter(http_get=http_get, api_key="demo"), lambda a: a.get_top_market_cap(limit=10), CoinGeckoDataError),
    ]
    for adapter, invoke, error_type in cases:
        with pytest.raises(error_type) as error:
            invoke(adapter)
        assert error.value.status_code == 451
        assert "No provider request was made" in str(error.value)
    assert calls == []


def test_uncleared_provider_cache_is_not_served(monkeypatch):
    _disable_all_provider_clearance(monkeypatch)
    paprika = CoinPaprikaAdapter()
    paprika._cache = (time.monotonic(), {"coins": [{"symbol": "BTC"}]})
    with pytest.raises(CoinPaprikaDataError) as paprika_error:
        paprika.get_top_market_cap(limit=10)
    assert paprika_error.value.status_code == 451

    lore = CoinLoreAdapter()
    lore._cache = (time.monotonic(), {"coins": [{"symbol": "BTC"}]})
    with pytest.raises(CoinLoreDataError) as lore_error:
        lore.get_cached_top_market_cap()
    assert lore_error.value.status_code == 451


def test_coinlore_refresh_status_does_not_leak_partial_provider_payload(monkeypatch):
    monkeypatch.setenv("COINLORE_DATA_USE_CLEARED", "false")
    adapter = CoinLoreAdapter()
    adapter._refresh_status = "refreshing"
    adapter._refresh_partial_coins = [{"id": "90", "symbol": "BTC"}]
    adapter._refresh_partial_received_at = "2026-12-26T00:00:00+00:00"
    status = adapter.refresh_status()
    assert status["status"] == "refreshing"
    assert status["partial_snapshot"] is None


def test_data_quality_reports_default_deny_provider_gate_state(monkeypatch):
    _disable_all_provider_clearance(monkeypatch)
    payload = main.data_quality()
    gates = {row["provider"]: row for row in payload["provider_data_use_gates"]}
    assert set(gates) == {
        "binance_spot", "binance_futures", "coinbase", "bybit",
        "kraken", "coinpaprika", "coinlore", "coingecko",
    }
    assert all(row["gate_enforced"] is True for row in gates.values())
    assert all(row["clearance_enabled"] is False for row in gates.values())
    assert all(row["default"] == "false" for row in gates.values())


def test_provider_gate_status_does_not_conflate_connectivity_with_clearance(monkeypatch):
    monkeypatch.setenv("BINANCE_DATA_ACCESS_ENABLED", "true")
    monkeypatch.setenv("BINANCE_SPOT_DATA_USE_CLEARED", "false")
    status = provider_data_use_gate_status("binance_spot")
    assert status["gate_enforced"] is True
    assert status["clearance_enabled"] is False
    assert status["required_environment_variable"] == "BINANCE_SPOT_DATA_USE_CLEARED"
    assert status["clearance_basis"] == "owner_attestation_only_not_verified_by_application"


def test_api_returns_451_and_does_not_call_bybit_when_not_cleared(monkeypatch):
    monkeypatch.setenv("BYBIT_DATA_USE_CLEARED", "false")
    calls = []
    monkeypatch.setattr(main.bybit_adapter, "_http_get", lambda url, timeout: calls.append(url) or b"{}")
    response = TestClient(main.app).get("/api/v1/market/bybit/BTCUSDT")
    assert response.status_code == 451
    assert response.json()["detail"]["upstream_status"] is None
    assert response.json()["detail"]["data_use_gate"] == "blocked"
    assert response.json()["detail"]["provider_request_made"] is False
    assert calls == []


def test_api_returns_451_and_does_not_fallback_when_coinpaprika_not_cleared(monkeypatch):
    monkeypatch.setenv("COINPAPRIKA_DATA_USE_CLEARED", "false")
    calls = []
    monkeypatch.setattr(main.coinpaprika_adapter, "_http_get", lambda url, timeout: calls.append(url) or b"{}")
    monkeypatch.setattr(main.coinlore_adapter, "get_directory", lambda **kwargs: pytest.fail("must not query fallback"))
    response = TestClient(main.app).get("/api/v1/coins/top-market-cap")
    assert response.status_code == 451
    assert response.json()["detail"]["source"] == "coinpaprika"
    assert response.json()["detail"]["data_use_gate"] == "blocked"
    assert response.json()["detail"]["provider_request_made"] is False
    assert calls == []


def test_uncleared_coingecko_cache_is_not_served(monkeypatch):
    monkeypatch.setenv("COINGECKO_DATA_USE_CLEARED", "false")
    adapter = CoinGeckoAdapter(api_key="demo")
    adapter._top_market_cache = (time.monotonic(), {"coins": [{"id": "bitcoin"}]})
    with pytest.raises(CoinGeckoDataError) as error:
        adapter.get_top_market_cap(limit=10)
    assert error.value.status_code == 451


def test_api_returns_451_and_does_not_call_coinlore_when_not_cleared(monkeypatch):
    monkeypatch.setenv("COINLORE_DATA_USE_CLEARED", "false")
    calls = []
    monkeypatch.setattr(main.coinlore_adapter, "_request_json", lambda url: calls.append(url) or b"{}")
    response = TestClient(main.app).get("/api/v1/coins?search=bitcoin")
    assert response.status_code == 451
    assert response.json()["detail"]["source"] == "coinlore"
    assert response.json()["detail"]["data_use_gate"] == "blocked"
    assert response.json()["detail"]["provider_request_made"] is False
    assert calls == []


def test_uncleared_binance_spot_and_futures_caches_are_not_served(monkeypatch):
    _disable_all_provider_clearance(monkeypatch)
    spot = BinanceSpotAdapter()
    spot._universe_snapshot_cache = (time.monotonic(), {"symbols": [{"symbol": "BTCUSDT"}]})
    with pytest.raises(ExchangeDataError) as spot_error:
        spot.get_spot_universe_snapshot()
    assert spot_error.value.status_code == 451

    futures = BinanceFuturesResearchAdapter()
    futures._cache[("BTCUSDT", "1h", 30)] = (time.monotonic(), {"symbol": "BTCUSDT", "candles": []})
    with pytest.raises(BinanceFuturesResearchError) as futures_error:
        futures.get_research("BTCUSDT", "1h", 30)
    assert futures_error.value.status_code == 451
