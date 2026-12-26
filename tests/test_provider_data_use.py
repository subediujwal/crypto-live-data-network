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
