from datetime import datetime, timedelta, timezone
from fastapi import HTTPException
import base64
from fastapi.testclient import TestClient

from app import main

client = TestClient(main.app)


def _summary(symbol, exchange="bybit", fallback=True, verified=False):
    now = datetime.now(timezone.utc)
    event_time = now - timedelta(milliseconds=500)
    trade = ({
        "exchange": exchange, "symbol": symbol,
        "source_timestamp": event_time.isoformat(), "received_at": now.isoformat(),
        "data_status": "verified_recent_trade", "live_verified": True,
        "price": "100", "size": "1",
        "freshness": {"age_ms": 500, "max_age_ms": 30_000},
        **({"source_age_ms": 500} if exchange == "bybit" else {}),
    } if verified else None)
    return {
        "report_type": "market_research_summary",
        "request": {
            "symbol": symbol, "exchange": exchange, "timeframe": "1h",
            "requested_candles": 100, "fallback_used": fallback,
        },
        "candle_window": {
            "exchange": exchange, "received_at": now.isoformat(),
            "source": exchange + " public candles",
        },
        "technical_analysis": {
            "latest_close": "100", "trend": "bullish", "rsi_14": 55.0,
        },
        "data_quality": {"recent_trade_live_verified": verified},
        "market_observation": trade,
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
    assert body["status"] == "partial"
    assert body["data_status"] == "partial_or_unavailable"
    assert body["sources"] == ["bybit"]
    assert body["fallback_used"] is True
    assert body["cache_status"] == "fresh"
    assert len(body["reports"]) == 5
    assert len(calls) == 5
    assert body["scan_counts"] == {
        "symbols_requested": 5,
        "symbols_scanned_successfully": 5,
        "symbols_failed": 0,
        "symbols_with_verified_recent_trade": 0,
        "symbols_with_unverified_freshness": 5,
        "fallback_symbols": 5,
    }
    assert body["last_successful_scan_at"] == body["generated_at"]
    assert body["last_complete_scan_at"] is None
    assert len(body["freshness_warnings"]) == 5
    assert "GITHUB_RESEARCH_READ_TOKEN" not in response.text



def test_hourly_research_is_completed_only_when_each_symbol_has_fresh_trade(monkeypatch):
    _reset_cache(monkeypatch)
    calls = []

    def fake_summary(symbol, interval, limit):
        calls.append(symbol)
        return _summary(symbol, exchange="bybit", fallback=True, verified=True)

    monkeypatch.setattr(main, "get_research_summary", fake_summary)
    response = client.get("/api/v1/research/hourly/latest")
    body = response.json()
    assert response.status_code == 200
    assert body["status"] == "completed"
    assert body["data_status"] == "fresh"
    assert body["scan_counts"]["symbols_requested"] == 5
    assert body["scan_counts"]["symbols_scanned_successfully"] == 5
    assert body["scan_counts"]["symbols_failed"] == 0
    assert body["scan_counts"]["symbols_with_verified_recent_trade"] == 5
    assert body["scan_counts"]["symbols_with_unverified_freshness"] == 0
    assert body["scan_counts"]["fallback_symbols"] == 5
    assert body["last_complete_scan_at"] == body["generated_at"]
    assert len(calls) == 5


def test_hourly_report_exposes_stale_observation_without_promoting_to_fresh(monkeypatch):
    _reset_cache(monkeypatch)

    def fake_summary(symbol, interval, limit):
        return _summary(symbol, exchange="binance", fallback=False, verified=False)

    monkeypatch.setattr(main, "get_research_summary", fake_summary)
    body = client.get("/api/v1/research/hourly/latest").json()
    assert body["status"] == "partial"
    assert body["scan_counts"]["symbols_scanned_successfully"] == 5
    assert body["scan_counts"]["symbols_failed"] == 0
    assert body["scan_counts"]["symbols_with_verified_recent_trade"] == 0
    assert body["scan_counts"]["symbols_with_unverified_freshness"] == 5
    assert body["cache_ttl_seconds"] == 300
    assert body["last_complete_scan_at"] is None


def test_hourly_api_rejects_unverified_fresh_flag_when_trade_venue_mismatches(monkeypatch):
    _reset_cache(monkeypatch)

    def fake_summary(symbol, interval, limit):
        report = _summary(symbol, exchange="binance", fallback=False, verified=True)
        report["market_observation"]["exchange"] = "bybit"
        return report

    monkeypatch.setattr(main, "get_research_summary", fake_summary)
    body = client.get("/api/v1/research/hourly/latest").json()
    assert body["status"] == "partial"
    assert body["scan_counts"]["symbols_scanned_successfully"] == 5
    assert body["scan_counts"]["symbols_failed"] == 0
    assert body["scan_counts"]["symbols_with_verified_recent_trade"] == 0
    assert body["scan_counts"]["symbols_with_unverified_freshness"] == 5
    assert len(body["freshness_warnings"]) == 5
    assert body["last_complete_scan_at"] is None


def test_hourly_api_rejects_mismatched_symbol_identity_per_market(monkeypatch):
    _reset_cache(monkeypatch)

    def fake_summary(symbol, interval, limit):
        report = _summary(symbol, exchange="binance", fallback=False, verified=True)
        if symbol == "BTCUSDT":
            report["request"]["symbol"] = "ETHUSDT"
        return report

    monkeypatch.setattr(main, "get_research_summary", fake_summary)
    body = client.get("/api/v1/research/hourly/latest").json()
    assert body["status"] == "partial"
    assert body["scan_counts"]["symbols_requested"] == 5
    assert body["scan_counts"]["symbols_scanned_successfully"] == 4
    assert body["scan_counts"]["symbols_failed"] == 1
    assert body["scan_counts"]["symbols_with_verified_recent_trade"] == 4
    assert [error["symbol"] for error in body["errors"]] == ["BTCUSDT"]


def test_hourly_scan_deadline_marks_unattempted_symbols_unavailable(monkeypatch):
    _reset_cache(monkeypatch)
    monkeypatch.setattr(main, "HOURLY_RESEARCH_SCAN_DEADLINE_SECONDS", 0.0)
    calls = []

    def should_not_run(symbol, interval, limit):
        calls.append(symbol)
        return _summary(symbol, verified=True)

    monkeypatch.setattr(main, "get_research_summary", should_not_run)
    response = client.get("/api/v1/research/hourly/latest")
    body = response.json()
    assert response.status_code == 200
    assert calls == []
    assert body["status"] == "unavailable"
    assert body["scan_deadline_seconds"] == 0.0
    assert body["scan_counts"]["symbols_requested"] == 5
    assert body["scan_counts"]["symbols_scanned_successfully"] == 0
    assert body["scan_counts"]["symbols_failed"] == 5
    assert {item["failure_class"] for item in body["errors"]} == {"scan_deadline_exceeded"}


def test_hourly_latest_returns_bounded_retry_after_when_another_scan_holds_lock(monkeypatch):
    monkeypatch.setattr(main, "HOURLY_RESEARCH_LOCK_WAIT_SECONDS", 0.01)
    assert main._hourly_research_lock.acquire(blocking=False)
    try:
        response = client.get("/api/v1/research/hourly/latest")
    finally:
        main._hourly_research_lock.release()
    assert response.status_code == 503
    assert response.headers["retry-after"] == "5"
    assert response.json()["detail"]["data_status"] == "unavailable"


def test_hourly_history_returns_bounded_retry_after_during_scan(monkeypatch):
    monkeypatch.setattr(main, "HOURLY_RESEARCH_LOCK_WAIT_SECONDS", 0.01)
    assert main._hourly_research_lock.acquire(blocking=False)
    try:
        response = client.get("/api/v1/research/hourly/history")
    finally:
        main._hourly_research_lock.release()
    assert response.status_code == 503
    assert response.headers["retry-after"] == "5"
    assert response.json()["detail"]["data_status"] == "unavailable"


def test_expired_trade_event_invalidates_report_cache_before_it_is_served(monkeypatch):
    _reset_cache(monkeypatch)
    calls = []

    def fake_summary(symbol, interval, limit):
        calls.append(symbol)
        return _summary(symbol, exchange="binance", fallback=False, verified=True)

    monkeypatch.setattr(main, "get_research_summary", fake_summary)
    first = client.get("/api/v1/research/hourly/latest")
    assert first.status_code == 200
    assert first.json()["status"] == "completed"
    assert len(calls) == 5

    cached = main._hourly_research_cache["report"]
    cached["reports"][0]["market_observation"]["source_timestamp"] = "2026-12-24T00:00:00+00:00"
    cached["reports"][0]["market_observation"]["freshness"]["age_ms"] = 100

    second = client.get("/api/v1/research/hourly/latest")
    assert second.status_code == 200
    assert second.json()["cache_status"] == "fresh"
    assert second.json()["status"] == "completed"
    assert len(calls) == 10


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
            }, headers={"Retry-After": "21"})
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
    assert body["errors"][0]["retry_after"] == "21"
    assert body["scan_counts"]["symbols_requested"] == 5
    assert body["scan_counts"]["symbols_scanned_successfully"] == 4
    assert body["scan_counts"]["symbols_failed"] == 1
    assert body["last_successful_scan_at"] == body["generated_at"]
    assert body["last_complete_scan_at"] is None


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


def test_research_summary_does_not_fallback_on_binance_regional_restriction(monkeypatch):
    main._RESEARCH_SUMMARY_CANDLE_CACHE.clear()
    from app.exchanges.binance import ExchangeDataError

    calls = []

    def binance_server_time_failure(*args, **kwargs):
        raise ExchangeDataError("Binance regional restriction.", status_code=451, retry_after="123")

    def binance_klines_should_not_run(*args, **kwargs):
        calls.append("binance")
        raise AssertionError("Klines must not be requested after a server-time restriction.")

    def bybit_should_not_run(*args, **kwargs):
        calls.append("bybit")
        raise AssertionError("A regional restriction must not be bypassed with another venue.")

    monkeypatch.setattr(main.binance_adapter, "get_server_time_ms", binance_server_time_failure)
    monkeypatch.setattr(main.binance_adapter, "get_klines", binance_klines_should_not_run)
    monkeypatch.setattr(main.bybit_adapter, "get_klines", bybit_should_not_run)
    response = client.get("/api/v1/research/summary/BTCUSDT?interval=1h&limit=100")
    assert response.status_code == 451
    assert response.headers["retry-after"] == "123"
    detail = response.json()["detail"]
    assert detail["source"] == "binance"
    assert detail["upstream_status"] == 451
    assert detail["fallback_attempted"] is False
    assert calls == []



def test_binance_access_and_rate_limit_statuses_never_trigger_bybit_fallback(monkeypatch):
    from app.exchanges.binance import ExchangeDataError

    for status in (403, 429, 451):
        main._RESEARCH_SUMMARY_CANDLE_CACHE.clear()
        calls = []

        def restricted(*args, **kwargs):
            raise ExchangeDataError(
                f"Binance restricted with HTTP {status}.",
                status_code=status, retry_after="45",
                response_detail={"message": "source restriction"},
            )

        def bybit_should_not_run(*args, **kwargs):
            calls.append(True)
            raise AssertionError("Bybit must not be used to evade a primary venue restriction.")

        monkeypatch.setattr(main.binance_adapter, "get_server_time_ms", restricted)
        monkeypatch.setattr(main.bybit_adapter, "get_klines", bybit_should_not_run)
        response = client.get("/api/v1/research/summary/BTCUSDT?interval=1h&limit=100")
        assert response.status_code == status
        assert response.headers["retry-after"] == "45"
        assert response.json()["detail"]["upstream_detail"] == {"message": "source restriction"}
        assert response.json()["detail"]["fallback_attempted"] is False
        assert calls == []


def test_research_summary_returns_retryable_status_for_transient_provider_failures(monkeypatch):
    main._RESEARCH_SUMMARY_CANDLE_CACHE.clear()
    monkeypatch.setattr(main, "BYBIT_DATA_ACCESS_ENABLED", True)
    from app.exchanges.binance import ExchangeDataError

    def binance_failure(*args, **kwargs):
        raise ExchangeDataError("Binance unavailable.", status_code=503, retry_after="8")

    def bybit_failure(*args, **kwargs):
        raise ExchangeDataError("Bybit unavailable.", status_code=502)

    monkeypatch.setattr(main.binance_adapter, "get_server_time_ms", binance_failure)
    monkeypatch.setattr(main.bybit_adapter, "get_klines", bybit_failure)
    response = client.get("/api/v1/research/summary/ETHUSDT?interval=1h&limit=100")
    assert response.status_code == 503
    assert response.headers["retry-after"] == "8"
    detail = response.json()["detail"]
    assert detail["binance"]["upstream_status"] == 503
    assert detail["bybit"]["upstream_status"] == 502


def test_research_summary_preserves_bybit_rate_limit_status(monkeypatch):
    main._RESEARCH_SUMMARY_CANDLE_CACHE.clear()
    monkeypatch.setattr(main, "BYBIT_DATA_ACCESS_ENABLED", True)
    from app.exchanges.binance import ExchangeDataError

    def binance_failure(*args, **kwargs):
        raise ExchangeDataError("Binance unavailable.", status_code=503, retry_after="8")

    def bybit_rate_limit(*args, **kwargs):
        raise ExchangeDataError("Bybit rate limited.", status_code=429, retry_after="17")

    monkeypatch.setattr(main.binance_adapter, "get_server_time_ms", binance_failure)
    monkeypatch.setattr(main.bybit_adapter, "get_klines", bybit_rate_limit)
    response = client.get("/api/v1/research/summary/SOLUSDT?interval=1h&limit=100")
    assert response.status_code == 429
    assert response.headers["retry-after"] == "17"
    detail = response.json()["detail"]
    assert detail["binance"]["upstream_status"] == 503
    assert detail["bybit"]["upstream_status"] == 429


def test_research_summary_does_not_fallback_after_binance_rate_limit(monkeypatch):
    main._RESEARCH_SUMMARY_CANDLE_CACHE.clear()
    from app.exchanges.binance import ExchangeDataError

    calls = []

    def binance_rate_limit(*args, **kwargs):
        raise ExchangeDataError("Binance rate limited.", status_code=429, retry_after="60")

    def bybit_should_not_run(*args, **kwargs):
        calls.append(True)
        raise AssertionError("A Binance rate limit must not be bypassed with Bybit.")

    monkeypatch.setattr(main.binance_adapter, "get_server_time_ms", binance_rate_limit)
    monkeypatch.setattr(main.bybit_adapter, "get_klines", bybit_should_not_run)
    response = client.get("/api/v1/research/summary/BNBUSDT?interval=1h&limit=100")
    assert response.status_code == 429
    assert response.headers["retry-after"] == "60"
    assert response.json()["detail"]["fallback_attempted"] is False
    assert calls == []


def test_research_candle_cache_age_is_added_to_freshness_window():
    market = {
        "exchange": "binance",
        "latest_completed_candle_age_ms": 3_600_000,
    }
    fresh = main._research_cache_freshness(market, 10, 3_600_000)
    stale = main._research_cache_freshness(market, 20, 3_600_000)
    assert fresh["fresh"] is True
    assert fresh["candle_age_ms"] == 3_610_000
    assert stale["fresh"] is False
    assert stale["candle_age_ms"] == 3_620_000


def test_bybit_cache_age_is_added_to_exchange_server_time_age():
    market = {
        "exchange": "bybit",
        "latest_completed_candle_age_ms": 1_000,
        "source_age_ms": 29_000,
    }
    fresh = main._research_cache_freshness(market, 0.5, 3_600_000)
    stale = main._research_cache_freshness(market, 2, 3_600_000)
    assert fresh["fresh"] is True
    assert fresh["source_age_ms"] == 29_500
    assert stale["fresh"] is False
    assert stale["source_age_ms"] == 31_000


def test_research_candle_cache_age_rejects_invalid_metadata():
    assert main._research_cache_freshness({}, 1, 3_600_000)["fresh"] is False
    assert main._research_cache_freshness(
        {"exchange": "binance", "latest_completed_candle_age_ms": True},
        0, 3_600_000,
    )["fresh"] is False


def test_cached_completed_report_requires_all_five_fresh_unique_symbols(monkeypatch):
    reports = [
        _summary(symbol, exchange="binance", fallback=False, verified=True)
        for symbol in main.HOURLY_RESEARCH_SYMBOLS
    ]
    cached = {"status": "completed", "reports": reports, "errors": []}
    assert main._hourly_cached_report_has_fresh_trade_events(cached) is True

    missing_freshness = {
        **cached,
        "reports": [dict(item) for item in reports],
    }
    missing_freshness["reports"][0]["data_quality"] = {"recent_trade_live_verified": False}
    assert main._hourly_cached_report_has_fresh_trade_events(missing_freshness) is False

    missing_symbol = {**cached, "reports": reports[:-1]}
    assert main._hourly_cached_report_has_fresh_trade_events(missing_symbol) is False

    duplicate_symbol = {**cached, "reports": reports[:-1] + [reports[0]]}
    assert main._hourly_cached_report_has_fresh_trade_events(duplicate_symbol) is False


def test_partial_cached_report_can_remain_cached_but_never_become_complete():
    reports = [
        _summary(symbol, exchange="binance", fallback=False, verified=False)
        for symbol in main.HOURLY_RESEARCH_SYMBOLS
    ]
    partial = {"status": "partial", "reports": reports, "errors": []}
    assert main._hourly_cached_report_has_fresh_trade_events(partial) is True

    invalid_status = {"status": "completed", "reports": reports}
    assert main._hourly_cached_report_has_fresh_trade_events(invalid_status) is False


def test_unavailable_hourly_attempt_preserves_prior_success_timestamps(monkeypatch):
    _reset_cache(monkeypatch)
    previous_complete = "2026-12-25T19:00:00+00:00"
    previous_partial = "2026-12-25T20:00:00+00:00"
    main._hourly_research_history.extend([
        {
            "generated_at": previous_complete, "status": "completed",
            "symbols_completed": 5, "symbols_failed": 0,
        },
        {
            "generated_at": previous_partial, "status": "partial",
            "symbols_completed": 3, "symbols_failed": 2,
        },
    ])

    def unavailable(symbol, interval, limit):
        raise HTTPException(
            status_code=503,
            detail={"error": "both research sources unavailable"},
        )

    monkeypatch.setattr(main, "get_research_summary", unavailable)
    response = client.get("/api/v1/research/hourly/latest")
    body = response.json()

    assert response.status_code == 200
    assert body["status"] == "unavailable"
    assert body["last_attempted_at"] == body["generated_at"]
    assert body["last_successful_scan_at"] == previous_partial
    assert body["last_complete_scan_at"] == previous_complete
    assert body["last_successful_fresh_scan_at"] == previous_complete
    assert body["scan_counts"]["symbols_requested"] == 5
    assert body["scan_counts"]["symbols_scanned_successfully"] == 0
    assert body["scan_counts"]["symbols_failed"] == 5


def test_research_summary_uses_independent_bybit_source_after_binance_418(monkeypatch):
    main._RESEARCH_SUMMARY_CANDLE_CACHE.clear()
    monkeypatch.setattr(main, "BYBIT_DATA_ACCESS_ENABLED", True)
    from datetime import datetime, timedelta, timezone
    from app.exchanges.binance import ExchangeDataError

    server_time = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    calls = []

    def binance_ban(*args, **kwargs):
        raise ExchangeDataError("Binance IP ban.", status_code=418, retry_after="120", response_detail={"message": "banned"})

    def bybit_candles(symbol, interval, limit, category="spot"):
        calls.append(("candles", symbol, interval, category))
        candles = []
        start = server_time - timedelta(hours=limit)
        for index in range(limit):
            opened = start + timedelta(hours=index)
            closed = opened + timedelta(hours=1)
            candles.append({
                "open_time": opened.isoformat(), "close_time": closed.isoformat(),
                "open": str(100 + index), "high": str(102 + index),
                "low": str(99 + index), "close": str(101 + index),
                "volume": "10", "is_closed": True,
            })
        return {
            "exchange": "bybit", "symbol": symbol, "timeframe": interval,
            "source": "Bybit public candles", "source_url": "https://example.invalid/bybit",
            "received_at": datetime.now(timezone.utc).isoformat(),
            "source_timestamp": server_time.isoformat(),
            "source_timestamp_ms": int(server_time.timestamp() * 1000),
            "source_age_ms": 100, "timestamp_semantics": "exchange server time",
            "data_status": "timestamped_candles", "live_verified": False,
            "candles": candles, "fallback": None,
        }

    def bybit_trade(symbol, max_age_seconds=30, category="spot"):
        received = datetime.now(timezone.utc)
        event = received - timedelta(milliseconds=250)
        calls.append(("trade", symbol, category))
        return {
            "exchange": "bybit", "symbol": symbol, "price": "100", "size": "1",
            "source_timestamp": event.isoformat(), "received_at": received.isoformat(),
            "source_age_ms": 250,
            "freshness": {"age_ms": 250, "max_age_ms": max_age_seconds * 1000},
            "data_status": "verified_recent_trade", "live_verified": True,
            "category": category,
        }

    monkeypatch.setattr(main.binance_adapter, "get_server_time_ms", binance_ban)
    monkeypatch.setattr(main.bybit_adapter, "get_klines", bybit_candles)
    monkeypatch.setattr(main.bybit_adapter, "get_recent_trade", bybit_trade)
    response = client.get("/api/v1/research/summary/BTCUSDT?interval=1h&limit=50")

    assert response.status_code == 200, response.text
    report = response.json()
    assert report["request"]["exchange"] == "bybit"
    assert report["request"]["fallback_used"] is True
    assert report["request"]["primary_upstream_status"] == 418
    assert report["request"]["primary_retry_after"] == "120"
    assert report["request"]["primary_upstream_detail"] == {"message": "banned"}
    assert report["candle_window"]["fallback"]["primary_upstream_status"] == 418
    assert report["candle_window"]["fallback"]["primary_retry_after"] == "120"
    assert report["candle_window"]["fallback"]["primary_upstream_detail"] == {"message": "banned"}
    assert report["candle_window"]["exchange"] == "bybit"
    assert report["market_observation"]["exchange"] == "bybit"
    assert report["data_quality"]["recent_trade_live_verified"] is True
    assert [item[0] for item in calls] == ["candles", "trade"]
