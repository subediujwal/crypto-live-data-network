"""Shared test-only provider clearance.

Legacy adapter tests intentionally exercise fake transports. Their clearance is
explicitly enabled before test-module imports; policy-specific tests override
the flags to false. Production defaults remain fail-closed.
"""
import os

_PROVIDER_FLAGS = (
    "BINANCE_SPOT_DATA_USE_CLEARED",
    "BINANCE_USDM_FUTURES_DATA_USE_CLEARED",
    "COINBASE_DATA_USE_CLEARED",
    "BYBIT_DATA_USE_CLEARED",
    "KRAKEN_DATA_USE_CLEARED",
    "COINPAPRIKA_DATA_USE_CLEARED",
    "COINLORE_DATA_USE_CLEARED",
)
_PREVIOUS = {}


def pytest_configure(config):
    for name in _PROVIDER_FLAGS:
        _PREVIOUS[name] = os.environ.get(name)
        os.environ[name] = "true"


def pytest_unconfigure(config):
    for name, value in _PREVIOUS.items():
        if value is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = value
