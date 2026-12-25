from fastapi import HTTPException
import base64
from fastapi.testclient import TestClient

from app import main

client = TestClient(main.app)


def _summary(symbol, exchange="bybit", fallback=True):
    return {
        "report_type": "market_research_summary",
        "request": {
            "symbol": symbol, "exchange": exchange, "timeframe": "1h",
            "requested_candles": 100, "fallback_used": fallback,
        },
        "candle_window": {
            "exchange": exchange, "timeframe": "1h", "received_at": "2026-12-24T00:00:00+00:00",
            "source": exchange + " public candles",
            "source_url": "https://example.invalid/" + exchange + "/klines",
            "source_timestamp": "2026-12-23T23:59:59+00:00",
            "source_timestamp_semantics": "last_completed_candle_close_boundary_exclusive",
            "source_age_ms": 1000,
            "input_candles": 100,
            "completed_candles": 99,
            "requested_candles": 100,
            "freshness": {"status": "partial", "source_age_ms": 1000},
            "completion_time_reference": "bybit_response_server_time" if exchange == "bybit" else "exchange_server_time",
            "completion_time_timestamp": "2026-12-24T00:00:00+00:00",
        },
        "technical_analysis": {
            "latest_close": "100", "trend": "bullish", "rsi_14": 55.0,
        },
        "data_quality": {"recent_trade_live_verified": False},
        "market_observation": None,
    }


def _private_headers(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setenv("APP_ACCESS_USERNAME", "owner")
    monkeypatch.setenv("APP_ACCESS_PASSWORD", "test-password-with-more-than-16-chars")
    token = base64.b64encode(b"owner:test-password-with-more-than-16-chars").decode("ascii")
    return {"Authorization": f"Basic {token}"}


def _reset_cache(monkeypatch):
    monkeypatch.setattr(main, "_hourly_research_cache", {"cached_at": 0.0, "report": None})
    monkeypatch.setattr(main, "_hourly_research_history", [])
    monkeypatch.setattr(main, "_hourly_force_refresh_last_started_at", {})


def test_hourly_research_latest_works_without_private_github_token(monkeypatch):
    _reset_cache(monkeypatch)
    monkeypatch.delenv("GITHUB_RESEARCH_READ_TOKEN", raising=False)
    calls = []

    def fake_summary(symbol, interval, limit):
        calls.append((symbol, interval, limit))
        return _summary(symbol)

    monkeypatch.setattr(main, "get_research_summary", fake_summary)
    response = client.get("/api/v1/research/hourly/latest")
    assert response.status_code == 200
    body = response.json()
    assert body["report_type"] == "hourly_market_research"
    assert body["generation_mode"] == "on_demand_hourly_cache"
    assert "scheduled_interval_hours" not in body
    assert body["status"] == "completed"
    assert body["sources"] == ["bybit"]
    assert body["fallback_used"] is True
    assert body["cache_status"] == "fresh"
    assert len(body["reports"]) == 5
    assert len(calls) == 5
    assert "GITHUB_RESEARCH_READ_TOKEN" not in response.text


def test_hourly_research_latest_is_cached_and_history_is_process_local(monkeypatch):
    _reset_cache(monkeypatch)
    calls = []

    def fake_summary(symbol, interval, limit):
        calls.append(symbol)
        return _summary(symbol)

    monkeypatch.setattr(main, "get_research_summary", fake_summary)
    first = client.get("/api/v1/research/hourly/latest")
    second = client.get("/api/v1/research/hourly/latest")
    assert first.status_code == second.status_code == 200
    assert second.json()["cache_status"] == "cached"
    assert len(calls) == 5

    history = client.get("/api/v1/research/hourly/history")
    assert history.status_code == 200
    body = history.json()
    assert body["storage"] == "process_local"
    assert len(body["reports"]) == 1
    assert body["reports"][0]["symbols_completed"] == 5


def test_hourly_research_snapshot_preserves_mixed_venue_sources_and_fallback(monkeypatch):
    _reset_cache(monkeypatch)

    def fake_summary(symbol, interval, limit):
        if symbol in ("ETHUSDT", "XRPUSDT"):
            return _summary(symbol, exchange="binance", fallback=False)
        return _summary(symbol, exchange="bybit", fallback=True)

    monkeypatch.setattr(main, "get_research_summary", fake_summary)
    response = client.get("/api/v1/research/hourly/latest")
    assert response.status_code == 200
    body = response.json()
    assert body["sources"] == ["binance", "bybit"]
    assert body["fallback_used"] is True

    history = client.get("/api/v1/research/hourly/history")
    assert history.status_code == 200
    run = history.json()["reports"][0]
    assert run["sources"] == ["binance", "bybit"]
    assert run["fallback_used"] is True

    bybit = next(item for item in run["symbols"] if item["symbol"] == "BTCUSDT")
    assert bybit["exchange"] == "bybit"
    assert bybit["fallback_used"] is True
    assert bybit["source"] == "bybit public candles"
    assert bybit["completion_time_reference"] == "bybit_response_server_time"
    assert bybit["source_timestamp"] == "2026-12-23T23:59:59+00:00"
    assert bybit["source_timestamp_semantics"] == "last_completed_candle_close_boundary_exclusive"
    assert bybit["source_age_ms"] == 1000
    assert bybit["completed_candles"] == 99
    assert bybit["requested_candles"] == 100
    assert bybit["freshness"]["status"] == "partial"

    binance = next(item for item in run["symbols"] if item["symbol"] == "ETHUSDT")
    assert binance["exchange"] == "binance"
    assert binance["fallback_used"] is False
    assert binance["completion_time_reference"] == "exchange_server_time"


def test_hourly_research_partial_results_retry_sooner(monkeypatch):
    _reset_cache(monkeypatch)

    def fake_summary(symbol, interval, limit):
        if symbol == "ETHUSDT":
            raise HTTPException(status_code=503, detail={
                "error": "Binance and Bybit unavailable", "data_status": "unavailable",
            })
        return _summary(symbol)

    monkeypatch.setattr(main, "get_research_summary", fake_summary)
    response = client.get("/api/v1/research/hourly/latest")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "partial"
    assert body["cache_ttl_seconds"] == 300
    assert len(body["reports"]) == 4
    assert body["errors"][0]["symbol"] == "ETHUSDT"
    assert body["errors"][0]["error"] == "Binance and Bybit unavailable"


def test_hourly_research_rejects_unknown_report_name():
    response = client.get("/api/v1/research/hourly/unknown")
    assert response.status_code == 404


def test_hourly_research_force_refresh_bypasses_fresh_process_cache(monkeypatch):
    _reset_cache(monkeypatch)
    headers = _private_headers(monkeypatch)
    calls = []

    def fake_summary(symbol, interval, limit):
        calls.append(symbol)
        return _summary(symbol)

    monkeypatch.setattr(main, "get_research_summary", fake_summary)
    first = client.get("/api/v1/research/hourly/latest", headers=headers)
    forced = client.get("/api/v1/research/hourly/latest?force=true", headers=headers)
    assert first.status_code == forced.status_code == 200
    assert first.json()["cache_status"] == "fresh"
    assert forced.json()["cache_status"] == "fresh"
    assert len(calls) == 10


def test_hourly_force_refresh_has_five_minute_cooldown(monkeypatch):
    _reset_cache(monkeypatch)
    headers = _private_headers(monkeypatch)
    calls = []

    def fake_summary(symbol, interval, limit):
        calls.append(symbol)
        return _summary(symbol)

    monkeypatch.setattr(main, "get_research_summary", fake_summary)
    initial = client.get("/api/v1/research/hourly/latest", headers=headers)
    forced = client.get("/api/v1/research/hourly/latest?force=true", headers=headers)
    cached = client.get("/api/v1/research/hourly/latest", headers=headers)
    blocked = client.get("/api/v1/research/hourly/latest?force=true", headers=headers)

    assert initial.status_code == forced.status_code == cached.status_code == 200
    assert cached.json()["cache_status"] == "cached"
    assert blocked.status_code == 429
    assert blocked.headers["retry-after"] == "300"
    assert blocked.json()["detail"]["retry_after_seconds"] == 300
    assert len(calls) == 10


def test_hourly_force_refresh_is_allowed_after_cooldown(monkeypatch):
    _reset_cache(monkeypatch)
    headers = _private_headers(monkeypatch)
    calls = []

    def fake_summary(symbol, interval, limit):
        calls.append(symbol)
        return _summary(symbol)

    monkeypatch.setattr(main, "get_research_summary", fake_summary)
    first = client.get("/api/v1/research/hourly/latest?force=true", headers=headers)
    main._hourly_force_refresh_last_started_at["latest"] = (
        main.time.monotonic() - main._hourly_force_refresh_cooldown_seconds - 1
    )
    second = client.get("/api/v1/research/hourly/latest?force=true", headers=headers)

    assert first.status_code == second.status_code == 200
    assert len(calls) == 10



def test_hourly_force_refresh_is_denied_in_public_mode(monkeypatch):
    _reset_cache(monkeypatch)
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    calls = []
    monkeypatch.setattr(main, "_generate_hourly_research_snapshot", lambda: calls.append(True) or {})
    response = client.get("/api/v1/research/hourly/latest?force=true")
    assert response.status_code == 403
    assert calls == []
