from datetime import datetime, timezone
import base64

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from starlette.requests import Request

from app import main

client = TestClient(main.app)


def _request(headers=None):
    return Request({"type": "http", "headers": headers or []})


def _enable_owner(monkeypatch):
    monkeypatch.setenv("BINANCE_FUTURES_DATA_ACCESS_ENABLED", "true")
    monkeypatch.setenv("BINANCE_FUTURES_SCANNER_ENABLED", "true")
    monkeypatch.setenv("APP_ACCESS_USERNAME", "owner")
    monkeypatch.setenv("APP_ACCESS_PASSWORD", "test-only-strong-password-123")
    token = base64.b64encode(b"owner:test-only-strong-password-123").decode("ascii")
    return {"Authorization": "Basic " + token}


def test_futures_detail_page_rejects_invalid_symbol():
    assert client.get("/futures/BTCUSD").status_code == 404
    assert client.get("/futures/BTCUSDT").status_code == 200


def test_futures_candles_api_is_disabled_by_default(monkeypatch):
    monkeypatch.delenv("BINANCE_FUTURES_DATA_ACCESS_ENABLED", raising=False)
    monkeypatch.delenv("BINANCE_FUTURES_SCANNER_ENABLED", raising=False)
    with pytest.raises(HTTPException) as error:
        main.get_binance_futures_candles("BTCUSDT", _request(), "1h")
    assert error.value.status_code == 503
    assert "written data-hosting permission" in error.value.detail


def test_futures_candles_api_requires_owner_authentication(monkeypatch):
    _enable_owner(monkeypatch)
    with pytest.raises(HTTPException) as error:
        main.get_binance_futures_candles("BTCUSDT", _request(), "1h")
    assert error.value.status_code == 401


def test_futures_candles_api_returns_only_validated_completed_perpetual_candles(monkeypatch):
    headers = _enable_owner(monkeypatch)
    scanner = main.binance_futures_signal_scanner
    interval_ms = 3_600_000
    server_ms = (int(datetime.now(timezone.utc).timestamp() * 1000) // interval_ms) * interval_ms
    now = datetime.fromtimestamp(server_ms / 1000, timezone.utc)
    monkeypatch.setattr(scanner, "clock", lambda: now)

    def rows():
        start = server_ms - 200 * interval_ms
        return [
            [start + i * interval_ms, "10", "12", "9", "11", "100",
             start + (i + 1) * interval_ms - 1, "1000", 10, "50", "500", "0"]
            for i in range(200)
        ]

    def fake_get(path, params=None):
        if path == "/fapi/v1/time":
            return {"serverTime": server_ms}, "time-url"
        if path == "/fapi/v1/exchangeInfo":
            return {"symbols": [{
                "symbol": "BTCUSDT", "baseAsset": "BTC", "quoteAsset": "USDT",
                "contractType": "PERPETUAL", "status": "TRADING",
            }]}, "exchange-info-url"
        if path == "/fapi/v1/ticker/24hr":
            return [{
                "symbol": "BTCUSDT", "quoteVolume": "123456", "lastPrice": "100",
                "closeTime": server_ms - 1000,
            }], "ticker-url"
        if path == "/fapi/v1/klines":
            assert params == {"symbol": "BTCUSDT", "interval": "1h", "limit": 200}
            return rows(), "klines-url"
        raise AssertionError(path)

    monkeypatch.setattr(scanner, "_get", fake_get)
    response = client.get("/api/v1/futures/BTCUSDT/candles?interval=1h", headers=headers)
    assert response.status_code == 200
    payload = response.json()
    assert payload["market_type"] == "USD-M Futures USDT perpetual"
    assert payload["symbol"] == "BTCUSDT"
    assert payload["timeframe"] == "1h"
    assert payload["candle_count"] == 200
    assert all(row["is_closed"] is True for row in payload["candles"])
    assert payload["source_url"] == "klines-url"
    assert "ema_20" in payload["analysis"]
    assert "ema_50" in payload["analysis"]
    assert "rsi_14" in payload["analysis"]
    assert "macd_histogram" in payload["analysis"]


def test_futures_candles_api_rejects_non_supported_timeframes(monkeypatch):
    headers = _enable_owner(monkeypatch)
    response = client.get("/api/v1/futures/BTCUSDT/candles?interval=1d", headers=headers)
    assert response.status_code == 422
