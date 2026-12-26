"""Shared test-only provider flags for mocked adapter tests.

Production defaults remain fail-closed. The fixture enables the Binance flag
only inside pytest so the existing fake-adapter tests can exercise provider paths;
policy-gate tests explicitly turn it off and assert fail-closed behavior.
"""
import pytest


@pytest.fixture(autouse=True)
def enable_mocked_binance_provider_for_unit_tests(monkeypatch):
    from app import main

    monkeypatch.setattr(main, "BINANCE_DATA_ACCESS_ENABLED", True)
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

@pytest.fixture(autouse=True)
def reset_process_local_request_budgets():
    """Keep global sliding-window budgets isolated between API tests."""
    from app import main

    middleware = main._find_request_budget_middleware(main.app)
    if middleware is None:
        return
    with middleware._lock:
        for events in middleware._events.values():
            events.clear()
        for name in middleware._allowed_total:
            middleware._allowed_total[name] = 0
            middleware._rejected_total[name] = 0

