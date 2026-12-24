import base64

from fastapi import HTTPException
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
            "exchange": exchange, "received_at": "2026-12-24T00:00:00+00:00",
            "source": exchange + " public candles",
        },
        "technical_analysis": {
            "latest_close": "100", "trend": "bullish", "rsi_14": 55.0,
        },
        "data_quality": {"recent_trade_live_verified": False},
        "market_observation": None,
    }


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
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    calls = []

    def fake_summary(symbol, interval, limit):
        calls.append(symbol)
        return _summary(symbol)

    monkeypatch.setattr(main, "get_research_summary", fake_summary)
    first = main.get_hourly_research_report("latest")
    forced = main.get_hourly_research_report("latest", force=True)
    assert first["cache_status"] == "fresh"
    assert forced["cache_status"] == "fresh"
    assert len(calls) == 10


def test_hourly_force_refresh_has_five_minute_cooldown(monkeypatch):
    _reset_cache(monkeypatch)
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    calls = []

    def fake_summary(symbol, interval, limit):
        calls.append(symbol)
        return _summary(symbol)

    monkeypatch.setattr(main, "get_research_summary", fake_summary)
    initial = main.get_hourly_research_report("latest")
    forced = main.get_hourly_research_report("latest", force=True)
    cached = main.get_hourly_research_report("latest")
    try:
        main.get_hourly_research_report("latest", force=True)
        raise AssertionError("Expected force cooldown to reject the second forced refresh")
    except HTTPException as exc:
        assert exc.status_code == 429
        assert exc.headers["Retry-After"] == "300"
        assert exc.detail["retry_after_seconds"] == 300

    assert initial["cache_status"] == forced["cache_status"] == "fresh"
    assert cached["cache_status"] == "cached"
    assert len(calls) == 10


def test_hourly_force_refresh_is_allowed_after_cooldown(monkeypatch):
    _reset_cache(monkeypatch)
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    calls = []

    def fake_summary(symbol, interval, limit):
        calls.append(symbol)
        return _summary(symbol)

    monkeypatch.setattr(main, "get_research_summary", fake_summary)
    first = main.get_hourly_research_report("latest", force=True)
    main._hourly_force_refresh_last_started_at["latest"] = (
        main.time.monotonic() - main._hourly_force_refresh_cooldown_seconds - 1
    )
    second = main.get_hourly_research_report("latest", force=True)

    assert first["cache_status"] == second["cache_status"] == "fresh"
    assert len(calls) == 10


def test_hourly_force_refresh_is_blocked_in_public_mode_but_cached_read_works(monkeypatch):
    _reset_cache(monkeypatch)
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    calls = []

    def fake_summary(symbol, interval, limit):
        calls.append(symbol)
        return _summary(symbol)

    monkeypatch.setattr(main, "get_research_summary", fake_summary)
    initial = client.get("/api/v1/research/hourly/latest")
    assert initial.status_code == 200
    assert initial.json()["cache_status"] == "fresh"
    assert len(calls) == 5

    response = client.get("/api/v1/research/hourly/latest?force=true")
    assert response.status_code == 403
    assert "private app access" in response.json()["detail"]
    assert len(calls) == 5
    assert "latest" not in main._hourly_force_refresh_last_started_at

    cached_read = client.get("/api/v1/research/hourly/latest")
    assert cached_read.status_code == 200
    assert cached_read.json()["cache_status"] == "cached"
    assert len(calls) == 5


def test_hourly_history_read_remains_public_when_force_flag_is_ignored(monkeypatch):
    _reset_cache(monkeypatch)
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    response = client.get("/api/v1/research/hourly/history?force=true")
    assert response.status_code == 200
    assert response.json()["storage"] == "process_local"


def test_hourly_force_refresh_requires_private_basic_auth(monkeypatch):
    _reset_cache(monkeypatch)
    password = "Test-Strong-Password-2026-12-25"
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setenv("APP_ACCESS_USERNAME", "owner")
    monkeypatch.setenv("APP_ACCESS_PASSWORD", password)
    calls = []

    def fake_summary(symbol, interval, limit):
        calls.append(symbol)
        return _summary(symbol)

    monkeypatch.setattr(main, "get_research_summary", fake_summary)
    unauthenticated = client.get("/api/v1/research/hourly/latest?force=true")
    token = base64.b64encode(f"owner:{password}".encode("utf-8")).decode("ascii")
    authenticated = client.get(
        "/api/v1/research/hourly/latest?force=true",
        headers={"Authorization": f"Basic {token}"},
    )

    assert unauthenticated.status_code == 401
    assert authenticated.status_code == 200
    assert authenticated.json()["cache_status"] == "fresh"
    assert len(calls) == 5
