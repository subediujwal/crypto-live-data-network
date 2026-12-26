import pytest
from fastapi import HTTPException, Response

import app.main as main


def test_binance_futures_research_is_hidden_in_public_mode(monkeypatch):
    calls = []
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_SCAN_ENABLED", True)
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_DATA_USE_CLEARED", True)
    monkeypatch.setattr(
        main.binance_futures_research_adapter,
        "get_research",
        lambda *args, **kwargs: calls.append((args, kwargs)) or {"symbol": "BTCUSDT"},
    )
    response = Response()

    with pytest.raises(HTTPException) as error:
        main.get_binance_futures_research("BTCUSDT", response)

    assert error.value.status_code == 404
    assert calls == []
    assert response.headers["Cache-Control"] == "no-store"


def test_binance_futures_research_requires_both_clearance_flags(monkeypatch):
    calls = []
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_SCAN_ENABLED", True)
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_DATA_USE_CLEARED", False)
    monkeypatch.setattr(
        main.binance_futures_research_adapter,
        "get_research",
        lambda *args, **kwargs: calls.append((args, kwargs)) or {"symbol": "BTCUSDT"},
    )

    with pytest.raises(HTTPException) as error:
        main.get_binance_futures_research("BTCUSDT", Response())

    assert error.value.status_code == 503
    assert error.value.detail["upstream_request_performed"] is False
    assert calls == []


def test_binance_futures_research_runs_only_when_private_and_cleared(monkeypatch):
    calls = []
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_SCAN_ENABLED", True)
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_DATA_USE_CLEARED", True)
    monkeypatch.setattr(
        main.binance_futures_research_adapter,
        "get_research",
        lambda symbol, interval, limit: calls.append((symbol, interval, limit))
        or {"symbol": symbol, "interval": interval, "limit": limit, "data_status": "available"},
    )
    response = Response()

    result = main.get_binance_futures_research("BTCUSDT", response, interval="1h", limit=100)

    assert result["symbol"] == "BTCUSDT"
    assert calls == [("BTCUSDT", "1h", 100)]
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers["Pragma"] == "no-cache"
