import pytest

from app.provider_data_use import (
    PROVIDER_CLEARANCE_ENV,
    ProviderDataUseError,
    provider_clearance_report,
    require_provider_clearance,
)


def test_provider_clearance_defaults_to_deny(monkeypatch):
    for env_var in PROVIDER_CLEARANCE_ENV.values():
        monkeypatch.delenv(env_var, raising=False)
    report = provider_clearance_report()
    assert set(report) == set(PROVIDER_CLEARANCE_ENV)
    assert all(item["cleared"] is False for item in report.values())


def test_uncleared_provider_blocks_before_transport(monkeypatch):
    from app.exchanges.binance import BinanceSpotAdapter, ExchangeDataError

    monkeypatch.setenv("BINANCE_SPOT_DATA_USE_CLEARED", "false")
    calls = []
    adapter = BinanceSpotAdapter(http_get=lambda url, timeout: calls.append(url))
    with pytest.raises(ExchangeDataError) as caught:
        adapter.get_price("BTCUSDT")
    assert caught.value.status_code == 451
    assert calls == []


def test_uncleared_provider_blocks_cached_market_data(monkeypatch):
    import time
    from app.exchanges.coinpaprika import CoinPaprikaAdapter, CoinPaprikaDataError

    monkeypatch.setenv("COINPAPRIKA_DATA_USE_CLEARED", "false")
    adapter = CoinPaprikaAdapter(http_get=lambda *args: pytest.fail("transport must not run"))
    adapter._cache = (time.monotonic(), {"coins": []})
    with pytest.raises(CoinPaprikaDataError) as caught:
        adapter.get_top_market_cap(limit=10)
    assert caught.value.status_code == 451


def test_connectivity_flag_does_not_override_data_use_clearance(monkeypatch):
    monkeypatch.setenv("BINANCE_DATA_ACCESS_ENABLED", "true")
    monkeypatch.setenv("BINANCE_SPOT_DATA_USE_CLEARED", "false")
    with pytest.raises(ProviderDataUseError):
        require_provider_clearance("binance")


def test_api_middleware_blocks_shared_research_cache_before_handler(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app

    monkeypatch.setenv("BINANCE_SPOT_DATA_USE_CLEARED", "true")
    monkeypatch.setenv("BYBIT_DATA_USE_CLEARED", "false")
    with TestClient(app) as client:
        response = client.get("/api/v1/research/summary/BTCUSDT?interval=1h&limit=100")
    assert response.status_code == 451
    payload = response.json()["detail"]
    assert payload["data_status"] == "blocked_by_policy"
    assert payload["blocked_providers"] == ["bybit"]
    assert payload["upstream_request_made"] is False


def test_api_middleware_blocks_aggregator_cache_until_all_providers_cleared(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app

    monkeypatch.setenv("COINPAPRIKA_DATA_USE_CLEARED", "true")
    monkeypatch.setenv("COINLORE_DATA_USE_CLEARED", "false")
    with TestClient(app) as client:
        response = client.get("/api/v1/coins/top-market-cap")
    assert response.status_code == 451
    assert response.json()["detail"]["blocked_providers"] == ["coinlore"]


def test_data_quality_reports_clearance_without_probing_upstream(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app

    for env_var in PROVIDER_CLEARANCE_ENV.values():
        monkeypatch.setenv(env_var, "false")
    with TestClient(app) as client:
        response = client.get("/api/v1/data-quality")
    assert response.status_code == 200
    payload = response.json()
    assert payload["data_use_gate_enforced"] is True
    assert set(payload["provider_data_use"]) == set(PROVIDER_CLEARANCE_ENV)
    assert all(not item["cleared"] for item in payload["provider_data_use"].values())


def test_scanner_cached_results_are_blocked_without_required_provider_clearance(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app

    monkeypatch.setenv("BINANCE_SPOT_DATA_USE_CLEARED", "true")
    monkeypatch.setenv("BINANCE_USDM_FUTURES_DATA_USE_CLEARED", "false")
    with TestClient(app) as client:
        response = client.get("/api/v1/scanner/scans/example/result")
    assert response.status_code == 451
    assert response.json()["detail"]["blocked_providers"] == ["binance_futures"]
    assert response.json()["detail"]["upstream_request_made"] is False
