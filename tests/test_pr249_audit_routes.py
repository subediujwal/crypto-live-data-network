"""Regressions from the PR #249 audit: route-level access and clearance switches."""
import pytest
from fastapi import HTTPException, Response

from app import main


def _forbidden(*args, **kwargs):
    raise AssertionError("a disabled provider was called")


def test_multi_timeframe_never_calls_bybit_while_its_access_switch_is_off(monkeypatch):
    def unavailable(*args, **kwargs):
        raise main.ExchangeDataError("Binance unavailable", status_code=503)

    monkeypatch.setattr(main, "BYBIT_DATA_ACCESS_ENABLED", False)
    monkeypatch.setattr(main.binance_adapter, "get_klines", unavailable)
    monkeypatch.setattr(main.bybit_adapter, "get_klines", _forbidden)

    with pytest.raises(HTTPException) as error:
        main.get_multi_timeframe_analysis("AUDITBYBITUSDT", limit=60)
    assert error.value.status_code == 503
    assert all(row["fallback"]["used"] is False for row in error.value.detail["results"])


def test_multi_timeframe_honours_the_binance_access_switch(monkeypatch):
    monkeypatch.setattr(main, "BINANCE_DATA_ACCESS_ENABLED", False)
    for name in ("get_server_time_ms", "get_klines", "get_recent_trade"):
        monkeypatch.setattr(main.binance_adapter, name, _forbidden)
    monkeypatch.setattr(main.bybit_adapter, "get_klines", _forbidden)

    with pytest.raises(HTTPException) as error:
        main.get_multi_timeframe_analysis("AUDITBINANCEUSDT", limit=60)
    assert error.value.status_code == 503
    assert error.value.detail["provider_access_enabled"] is False


def test_saved_spot_job_is_withheld_without_data_use_clearance(monkeypatch):
    scan_id = "12345678-1234-4234-8234-123456789abc"

    class Store:
        def get(self, _):
            return {"scan_id": scan_id, "state": "completed", "scanner_type": "spot"}

    monkeypatch.setenv("BINANCE_SPOT_DATA_USE_CLEARED", "false")
    monkeypatch.setattr(main, "_ensure_scan_job_worker", lambda: (Store(), None))

    with pytest.raises(HTTPException) as error:
        main.get_scanner_job(scan_id, Response())
    assert error.value.status_code == 451
