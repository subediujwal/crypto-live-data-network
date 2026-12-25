import base64
from datetime import datetime, timezone

import pytest

from fastapi.testclient import TestClient

from app import main


client = TestClient(main.app)


@pytest.fixture(autouse=True)
def reset_analyst_request_budget():
    client.get("/health")
    middleware = main._find_request_budget_middleware(main.app)
    if middleware is not None and "analyst-report" in middleware._events:
        with middleware._lock:
            middleware._events["analyst-report"].clear()
            middleware._allowed_total["analyst-report"] = 0
            middleware._rejected_total["analyst-report"] = 0


def _private_headers(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setenv("APP_ACCESS_USERNAME", "analyst-owner")
    monkeypatch.setenv("APP_ACCESS_PASSWORD", "test-password-with-more-than-16-chars")
    token = base64.b64encode(
        b"analyst-owner:test-password-with-more-than-16-chars"
    ).decode("ascii")
    return {"Authorization": f"Basic {token}"}


def _analysis():
    return {
        "sample_size": 250,
        "completed_candles_only": True,
        "trend": "bullish",
        "rsi_14": 62.0,
        "macd_histogram": 1.25,
        "breakout": "bullish",
        "market_structure": "higher_highs_higher_lows",
        "atr_14": 10.0,
        "support_levels": [95.0],
        "resistance_levels": [105.0],
    }


def _trade(exchange, symbol, price, event_time):
    return {
        "exchange": exchange,
        "symbol": symbol,
        "price": str(price),
        "size": "0.01",
        "trade_id": f"{exchange}-trade-1",
        "source": f"{exchange.title()} public trade API",
        "source_url": f"https://{exchange}.example/public-trades",
        "source_timestamp": event_time,
        "received_at": datetime.now(timezone.utc).isoformat(),
        "data_status": "verified_recent_trade",
        "live_verified": True,
    }


def _interval_ms(interval):
    return {
        "15m": 900_000, "1h": 3_600_000, "4h": 14_400_000,
        "6h": 21_600_000, "1d": 86_400_000,
    }[interval]


def _sample_candles(interval, server_time_ms, count=250):
    step = _interval_ms(interval)
    current_open = server_time_ms - server_time_ms % step
    last_open = current_open - step
    rows = []
    for index in range(count):
        open_ms = last_open - (count - 1 - index) * step
        close_ms = open_ms + step - 1
        close = 100.0 + index * 0.1
        rows.append({
            "open_time": datetime.fromtimestamp(open_ms / 1000, timezone.utc).isoformat(),
            "close_time": datetime.fromtimestamp(close_ms / 1000, timezone.utc).isoformat(),
            "open": close - 0.05, "high": close + 0.1,
            "low": close - 0.15, "close": close,
            "volume": 100.0 + index, "is_closed": True,
        })
    return rows


def _install_analyst_fakes(monkeypatch, *, missing_timeframe=None, missing_same_quote_trades=False, gapped_timeframe=None):
    received_at = datetime.now(timezone.utc).isoformat()
    event_time = datetime.now(timezone.utc).isoformat()
    server_time_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    candle_calls = []
    trade_calls = []

    def fake_candle_payload(symbol, interval, limit):
        candle_calls.append((symbol, interval, limit))
        if interval == missing_timeframe:
            from app.exchanges.binance import ExchangeDataError
            raise ExchangeDataError("temporary candle source failure")
        candles = _sample_candles(interval, server_time_ms, limit)
        if interval == gapped_timeframe:
            candles.pop(len(candles) // 2)
        market = {
            "exchange": "binance",
            "symbol": symbol,
            "timeframe": interval,
            "source": "Binance Spot OHLCV",
            "source_url": "https://data-api.binance.vision/api/v3/klines",
            "received_at": received_at,
            "data_status": "historical_ohlcv",
            "candles": candles,
        }
        return {"market": market, "analysis": _analysis()}, "fresh", 0.0

    def fake_binance(symbol, max_age_seconds=30):
        trade_calls.append("binance")
        if missing_same_quote_trades:
            from app.exchanges.binance import ExchangeDataError
            raise ExchangeDataError("Binance recent trade unavailable")
        return _trade("binance", symbol, 100.0, event_time)

    def fake_bybit(symbol, max_age_seconds=30):
        trade_calls.append("bybit")
        if missing_same_quote_trades:
            from app.exchanges.binance import ExchangeDataError
            raise ExchangeDataError("Bybit recent trade unavailable")
        return _trade("bybit", symbol, 100.1, event_time)

    def fake_coinbase(product_id, max_age_seconds=30):
        trade_calls.append("coinbase")
        return _trade("coinbase", product_id, 99.9, event_time)

    monkeypatch.setattr(main, "_get_binance_analysis_payload", fake_candle_payload)
    monkeypatch.setattr(main.binance_adapter, "get_server_time_ms", lambda: server_time_ms)
    monkeypatch.setattr(main.binance_adapter, "get_recent_trade", fake_binance)
    monkeypatch.setattr(main.bybit_adapter, "get_recent_trade", fake_bybit)
    monkeypatch.setattr(main.coinbase_adapter, "get_recent_trade", fake_coinbase)
    return candle_calls, trade_calls


def test_analyst_api_is_private_only_and_does_not_fetch_in_public_mode(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    calls = []
    monkeypatch.setattr(main, "_get_binance_analysis_payload", lambda *args: calls.append(args))
    response = client.get("/api/v1/analysis/analyst/BTCUSDT")

    assert response.status_code == 403
    assert response.json()["detail"]["error"] == "analyst_api_requires_private_mode"
    assert calls == []


def test_analyst_api_requires_basic_auth_and_returns_five_timeframe_report(monkeypatch):
    headers = _private_headers(monkeypatch)
    candle_calls, trade_calls = _install_analyst_fakes(monkeypatch)

    unauthenticated = client.get("/api/v1/analysis/analyst/BTCUSDT")
    response = client.get("/api/v1/analysis/analyst/BTCUSDT", headers=headers)

    assert unauthenticated.status_code == 401
    assert response.status_code == 200
    report = response.json()
    assert [row["timeframe"] for row in report["timeframes"]] == ["15m", "1h", "4h", "6h", "1d"]
    assert report["data_quality"]["candle_coverage_status"] == "complete"
    assert report["data_quality"]["reference_trade_status"] == "fresh"
    assert report["data_quality"]["venue_spread_status"] == "event_time_aligned"
    assert report["current_market"]["quote_currency"] == "USDT"
    assert report["current_market"]["source"] == "binance"
    assert report["timeframes"][0]["source_url"] == "https://data-api.binance.vision/api/v3/klines"
    assert isinstance(report["timeframes"][0]["latest_completed_candle_close_time"], int)
    assert report["timeframes"][0]["source_timestamp"] == report["timeframes"][0]["latest_completed_candle_close_time"]
    assert report["timeframes"][0]["completed_candles_only"] is True
    assert report["data_quality"]["source_timestamp_coverage"] == "complete"
    assert report["data_quality"]["source_timestamped_timeframes"] == 5
    assert report["execution_enabled"] is False
    assert report["api_contract"]["candle_limit"] == 250
    assert report["api_contract"]["trade_observations"] == ["binance", "bybit"]
    assert len(candle_calls) == 5
    assert all(item[2] == 250 for item in candle_calls)
    assert sorted(trade_calls) == ["binance", "bybit"]


def test_analyst_api_preserves_partial_timeframe_coverage(monkeypatch):
    headers = _private_headers(monkeypatch)
    _install_analyst_fakes(monkeypatch, missing_timeframe="6h")

    response = client.get("/api/v1/analysis/analyst/BTCUSDT", headers=headers)

    assert response.status_code == 200
    report = response.json()
    assert report["data_quality"]["candle_coverage_status"] == "partial"
    missing = next(row for row in report["timeframes"] if row["timeframe"] == "6h")
    assert missing["data_status"] == "unavailable"
    assert "temporary candle source failure" in missing["error"]
    assert report["data_quality"]["source_timestamped_timeframes"] == 4


def test_analyst_api_does_not_use_wrong_quote_trade_as_reference(monkeypatch):
    headers = _private_headers(monkeypatch)
    _install_analyst_fakes(monkeypatch, missing_same_quote_trades=True)

    response = client.get("/api/v1/analysis/analyst/BTCUSDT", headers=headers)

    assert response.status_code == 200
    report = response.json()
    assert report["current_market"]["price"] is None
    assert report["current_market"]["quote_currency"] == "USDT"
    assert report["research_status"] == "no_opportunity"
    assert report["scenarios"]["bullish"] is None
    assert any("same quote currency" in reason for reason in report["no_opportunity_reasons"])


def test_analyst_api_rejects_unsupported_quote_suffix(monkeypatch):
    headers = _private_headers(monkeypatch)
    response = client.get("/api/v1/analysis/analyst/BTCEUR", headers=headers)
    assert response.status_code == 422


def test_analyst_api_reuses_fifteen_second_candle_cache_but_fetches_trades_fresh(monkeypatch):
    headers = _private_headers(monkeypatch)
    main._BINANCE_ANALYSIS_CACHE.clear()
    candle_calls = []
    trade_calls = []
    received_at = datetime.now(timezone.utc).isoformat()
    event_time = datetime.now(timezone.utc).isoformat()
    server_time_ms = int(datetime.now(timezone.utc).timestamp() * 1000)

    def fake_klines(symbol, interval, limit):
        candle_calls.append((symbol, interval, limit))
        return {
            "exchange": "binance",
            "symbol": symbol,
            "timeframe": interval,
            "source": "Binance Spot OHLCV",
            "source_url": "https://data-api.binance.vision/api/v3/klines",
            "received_at": received_at,
            "data_status": "historical_ohlcv",
            "candles": _sample_candles(interval, server_time_ms, limit),
        }

    def fake_binance(symbol, max_age_seconds=30):
        trade_calls.append("binance")
        return _trade("binance", symbol, 100.0, event_time)

    def fake_bybit(symbol, max_age_seconds=30):
        trade_calls.append("bybit")
        return _trade("bybit", symbol, 100.1, event_time)

    def fake_coinbase(product_id, max_age_seconds=30):
        trade_calls.append("coinbase")
        return _trade("coinbase", product_id, 99.9, event_time)

    monkeypatch.setattr(main.binance_adapter, "get_server_time_ms", lambda: server_time_ms)
    monkeypatch.setattr(main.binance_adapter, "get_klines", fake_klines)
    monkeypatch.setattr(main.binance_adapter, "get_recent_trade", fake_binance)
    monkeypatch.setattr(main.bybit_adapter, "get_recent_trade", fake_bybit)
    monkeypatch.setattr(main.coinbase_adapter, "get_recent_trade", fake_coinbase)

    first = client.get("/api/v1/analysis/analyst/BTCUSDT", headers=headers)
    second = client.get("/api/v1/analysis/analyst/BTCUSDT", headers=headers)

    assert first.status_code == 200
    assert second.status_code == 200
    assert len(candle_calls) == 5
    assert len(trade_calls) == 4

def test_analyst_api_queries_coinbase_only_for_usd_quote(monkeypatch):
    headers = _private_headers(monkeypatch)
    _, trade_calls = _install_analyst_fakes(monkeypatch)

    response = client.get("/api/v1/analysis/analyst/BTCUSD", headers=headers)

    assert response.status_code == 200
    assert sorted(trade_calls) == ["binance", "bybit", "coinbase"]
    assert response.json()["api_contract"]["trade_observations"] == ["binance", "bybit", "coinbase"]


def test_private_analyst_fails_closed_when_exchange_server_time_is_unavailable(monkeypatch):
    headers = _private_headers(monkeypatch)
    _install_analyst_fakes(monkeypatch)

    def fail_server_time():
        from app.exchanges.binance import ExchangeDataError
        raise ExchangeDataError("Binance server time unavailable", status_code=503)

    monkeypatch.setattr(main.binance_adapter, "get_server_time_ms", fail_server_time)
    response = client.get("/api/v1/analysis/analyst/BTCUSDT", headers=headers)

    assert response.status_code == 200
    report = response.json()
    assert report["research_status"] == "no_opportunity"
    assert report["scenarios"] == {"bullish": None, "bearish": None}
    assert all(row["data_status"] == "unavailable" for row in report["timeframes"])
    assert all("server time" in row["error"].lower() for row in report["timeframes"])


def test_private_analyst_rejects_gapped_4h_candle_history(monkeypatch):
    headers = _private_headers(monkeypatch)
    _install_analyst_fakes(monkeypatch, gapped_timeframe="4h")

    response = client.get("/api/v1/analysis/analyst/BTCUSDT", headers=headers)

    assert response.status_code == 200
    report = response.json()
    four_hour = next(row for row in report["timeframes"] if row["timeframe"] == "4h")
    assert four_hour["data_status"] == "unavailable"
    assert "missing intervals" in four_hour["error"]
    assert report["research_status"] == "no_opportunity"
    assert report["scenarios"] == {"bullish": None, "bearish": None}
