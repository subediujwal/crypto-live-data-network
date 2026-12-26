"""Test-only provider fixtures: adapter tests use fake transports, never live services."""
import pytest


@pytest.fixture(autouse=True)
def enable_provider_data_use_for_fake_transport_tests(monkeypatch):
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
        monkeypatch.setenv(name, "true")
