import json

import pytest
from fastapi import HTTPException

from app import main


def test_private_scanner_backtest_uses_binance_pair_and_btc_candles(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setattr(main, "BINANCE_DATA_ACCESS_ENABLED", True)
    monkeypatch.setattr(main, "UNIVERSE_SCAN_BINANCE_ENABLED", True)

    class FakeBinance:
        def __init__(self):
            self.calls = []

        def get_server_time_ms(self, *, force_refresh=False):
            assert force_refresh is True
            return 123456789

        def get_klines(self, symbol, interval, *, limit, server_time_ms):
            self.calls.append((symbol, interval, limit, server_time_ms))
            return {"candles": [{"is_closed": True}], "received_at": "2026-12-26T00:00:00+00:00"}

    adapter = FakeBinance()
    monkeypatch.setattr(main, "binance_adapter", adapter)
    monkeypatch.setattr(
        main,
        "run_walk_forward_backtest",
        lambda candles, benchmark, **kwargs: {
            "status": "completed",
            "symbol": kwargs["symbol"],
            "interval": kwargs["interval"],
            "out_of_sample": {"trade_count": 0},
        },
    )

    response = main.get_scanner_backtest("ETHUSDT", interval="1h", limit=500)
    payload = json.loads(response.body)

    assert payload["status"] == "completed"
    assert payload["source"]["exchange"] == "binance_spot"
    assert payload["source"]["benchmark_symbol"] == "BTCUSDT"
    assert adapter.calls == [
        ("ETHUSDT", "1h", 500, 123456789),
        ("BTCUSDT", "1h", 500, 123456789),
    ]


def test_scanner_backtest_rejects_non_usdt_symbols(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setattr(main, "BINANCE_DATA_ACCESS_ENABLED", True)
    monkeypatch.setattr(main, "UNIVERSE_SCAN_BINANCE_ENABLED", True)
    with pytest.raises(HTTPException) as exc:
        main.get_scanner_backtest("BTCUSD", interval="1h", limit=500)
    assert exc.value.status_code == 422


def test_scanner_backtest_is_private_and_provider_gated(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    with pytest.raises(HTTPException) as exc:
        main.get_scanner_backtest("ETHUSDT", interval="1h", limit=500)
    assert exc.value.status_code == 404

    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setattr(main, "BINANCE_DATA_ACCESS_ENABLED", False)
    monkeypatch.setattr(main, "UNIVERSE_SCAN_BINANCE_ENABLED", False)
    with pytest.raises(HTTPException) as exc:
        main.get_scanner_backtest("ETHUSDT", interval="1h", limit=500)
    assert exc.value.status_code == 503
