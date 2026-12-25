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
