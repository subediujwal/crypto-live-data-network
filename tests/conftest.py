"""Shared test-only provider flags for mocked adapter tests.

Production defaults remain fail-closed. Tests that exercise provider routes use
fake adapters and explicitly opt into those mocked paths in this process.
"""
import pytest


@pytest.fixture(autouse=True)
def enable_mocked_binance_provider_for_unit_tests(monkeypatch):
    from app import main

    monkeypatch.setattr(main, "BINANCE_DATA_ACCESS_ENABLED", True)
