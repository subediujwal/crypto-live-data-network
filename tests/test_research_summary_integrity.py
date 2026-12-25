from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app import main
from app.exchanges.binance import ExchangeDataError

client = TestClient(main.app)


def _server_time():
    return int(datetime(2026, 12, 25, 12, 30, tzinfo=timezone.utc).timestamp() * 1000)


def _market(symbol, server_time_ms, *, exchange="binance", inclusive=True, age_intervals=0, limit=60):
    interval_ms = 3_600_000
    current_open = (server_time_ms // interval_ms) * interval_ms
    latest_open = current_open - interval_ms - age_intervals * interval_ms
    first_open = latest_open - (limit - 1) * interval_ms
    candles = []
    for index in range(limit):
        open_ms = first_open + index * interval_ms
        close_ms = open_ms + interval_ms - 1 if inclusive else open_ms + interval_ms
        close = 100 + index
        candles.append({
            "open_time": datetime.fromtimestamp(open_ms / 1000, timezone.utc).isoformat(),
            "close_time": datetime.fromtimestamp(close_ms / 1000, timezone.utc).isoformat(),
            **({"close_time_ms": close_ms} if not inclusive else {}),
            "open": str(close - 0.5), "high": str(close + 1),
            "low": str(close - 1), "close": str(close), "volume": "10",
            "is_closed": close_ms < server_time_ms if inclusive else close_ms <= server_time_ms,
        })
    market = {
        "exchange": exchange,
        "symbol": symbol,
        "timeframe": "1h",
        "source": f"{exchange.title()} Spot OHLCV",
        "source_url": "https://example.invalid/klines",
        "received_at": datetime.fromtimestamp(server_time_ms / 1000, timezone.utc).isoformat(),
        "timestamp_semantics": "Exchange server time and candle boundary timestamps are distinct.",
        "data_status": "timestamped_candles",
        "live_verified": False,
        "candles": candles,
    }
    if exchange == "bybit":
        market["source_timestamp_ms"] = server_time_ms
        market["source_timestamp"] = datetime.fromtimestamp(server_time_ms / 1000, timezone.utc).isoformat()
    return market


def _clear_cache():
    main._RESEARCH_SUMMARY_CANDLE_CACHE.clear()


def test_research_summary_uses_exchange_clock_and_only_analyzes_completed_candles(monkeypatch):
    _clear_cache()
    server_time_ms = _server_time()
    monkeypatch.setattr(main.binance_adapter, "get_server_time_ms", lambda: server_time_ms)
    monkeypatch.setattr(
        main.binance_adapter, "get_klines",
        lambda symbol, interval, limit, *, server_time_ms=None: _market(symbol, server_time_ms, limit=limit),
    )
    monkeypatch.setattr(main.binance_adapter, "get_recent_trade", lambda symbol: {
        "exchange": "binance", "symbol": symbol, "price": "90000",
        "live_verified": True, "source_timestamp": "2026-12-25T12:29:59+00:00",
    })

    response = client.get("/api/v1/research/summary/BTCUSDT?interval=1h&limit=60")

    assert response.status_code == 200
    body = response.json()
    window = body["candle_window"]
    assert window["completion_time_reference"] == "exchange_server_time"
    assert window["source_timestamp_ms"] == server_time_ms
    assert window["candle_freshness_status"] == "fresh"
    assert window["completed_candle_count"] == 60
    assert window["analysis_candle_count"] == 60
    assert window["max_source_age_ms"] == 3_615_000
    assert window["live_verified"] is False
    assert body["technical_analysis"]["completed_candles_only"] is True


def test_research_summary_never_bypasses_binance_access_or_rate_restrictions(monkeypatch):
    _clear_cache()
    calls = []

    def restricted():
        raise ExchangeDataError("Binance rate limited", status_code=429, retry_after="15")

    monkeypatch.setattr(main.binance_adapter, "get_server_time_ms", restricted)
    monkeypatch.setattr(
        main.bybit_adapter, "get_klines",
        lambda *args, **kwargs: calls.append((args, kwargs)),
    )

    response = client.get("/api/v1/research/summary/BTCUSDT?interval=1h&limit=60")

    assert response.status_code == 503
    assert calls == []
    assert response.json()["detail"]["upstream_status"] == 429


def test_research_summary_uses_separately_attributed_bybit_when_binance_candles_are_stale(monkeypatch):
    _clear_cache()
    server_time_ms = _server_time()
    monkeypatch.setattr(main.binance_adapter, "get_server_time_ms", lambda: server_time_ms)
    monkeypatch.setattr(
        main.binance_adapter, "get_klines",
        lambda symbol, interval, limit, *, server_time_ms=None: _market(
            symbol, server_time_ms, age_intervals=2, limit=limit
        ),
    )
    monkeypatch.setattr(
        main.bybit_adapter, "get_klines",
        lambda symbol, interval, limit, category="spot": _market(
            symbol, server_time_ms, exchange="bybit", inclusive=False, limit=limit
        ),
    )
    monkeypatch.setattr(
        main.binance_adapter, "get_recent_trade",
        lambda symbol: (_ for _ in ()).throw(AssertionError("Binance trade must not be combined with Bybit candles")),
    )

    response = client.get("/api/v1/research/summary/ETHUSDT?interval=1h&limit=60")

    assert response.status_code == 200
    body = response.json()
    assert body["request"]["exchange"] == "bybit"
    assert body["request"]["fallback_used"] is True
    assert body["market_observation"] is None
    assert body["candle_window"]["completion_time_reference"] == "bybit_response_server_time"
    assert body["candle_window"]["candle_freshness_status"] == "fresh"
    assert body["candle_window"]["completed_candle_count"] == 60


def test_research_summary_rejects_stale_bybit_fallback(monkeypatch):
    _clear_cache()
    server_time_ms = _server_time()
    monkeypatch.setattr(main.binance_adapter, "get_server_time_ms", lambda: server_time_ms)
    monkeypatch.setattr(
        main.binance_adapter, "get_klines",
        lambda *args, **kwargs: (_ for _ in ()).throw(ExchangeDataError("Binance unavailable")),
    )
    monkeypatch.setattr(
        main.bybit_adapter, "get_klines",
        lambda symbol, interval, limit, category="spot": _market(
            symbol, server_time_ms, exchange="bybit", inclusive=False, age_intervals=2, limit=limit
        ),
    )

    response = client.get("/api/v1/research/summary/ETHUSDT?interval=1h&limit=60")

    assert response.status_code == 503
    assert "fresh" in response.json()["detail"]["error"]


def test_research_summary_rejects_calendar_month_without_upstream_calls(monkeypatch):
    _clear_cache()
    calls = []
    monkeypatch.setattr(main.binance_adapter, "get_server_time_ms", lambda: calls.append(True))
    response = client.get("/api/v1/research/summary/BTCUSDT?interval=1M&limit=60")
    assert response.status_code == 422
    assert calls == []
