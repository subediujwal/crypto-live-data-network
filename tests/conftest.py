"""Shared test-only provider clearance.

Legacy adapter tests intentionally exercise fake transports. Their clearance is
explicitly enabled here; policy-specific tests override the flags to false.
Production defaults remain fail-closed.
"""
import os

import pytest


@pytest.fixture(scope="session", autouse=True)
def enable_fake_provider_data_use_for_legacy_tests():
    names = (
        "BINANCE_SPOT_DATA_USE_CLEARED",
        "BINANCE_USDM_FUTURES_DATA_USE_CLEARED",
        "COINBASE_DATA_USE_CLEARED",
        "BYBIT_DATA_USE_CLEARED",
        "KRAKEN_DATA_USE_CLEARED",
        "COINPAPRIKA_DATA_USE_CLEARED",
        "COINLORE_DATA_USE_CLEARED",
    )
    previous = {name: os.environ.get(name) for name in names}
    for name in names:
        os.environ[name] = "true"
    yield
    for name, value in previous.items():
        if value is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = value
