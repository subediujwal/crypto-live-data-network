import base64
import json

import pytest
from fastapi.testclient import TestClient

from app import main

client = TestClient(main.app)


def _report(status="completed", reports=None, generation_mode="github_actions_scheduled"):
    return {
        "schema_version": "1.0",
        "report_type": "hourly_market_research",
        "status": status,
        "generation_mode": generation_mode,
        "started_at": "2026-12-25T12:00:00+00:00",
        "generated_at": "2026-12-25T12:00:03+00:00",
        "scheduled_interval_hours": 1,
        "source": "Binance Spot primary with separately attributed Bybit Spot fallback",
        "sources": ["binance"],
        "fallback_used": False,
        "coverage": ["BTCUSDT", "ETHUSDT", "BNBUSDT", "XRPUSDT", "SOLUSDT"],
        "timeframe": "1h",
        "requested_candles": 100,
        "reports": reports if reports is not None else [{
            "request": {"symbol": "BTCUSDT", "fallback_used": False},
            "candle_window": {"exchange": "binance"},
            "technical_analysis": {"latest_close": 100.0},
        }],
        "errors": [],
        "limitations": [],
    }


def _history():
    return {
        "schema_version": "1.0",
        "retention_runs": 24,
        "reports": [{
            "generated_at": "2026-12-25T12:00:03+00:00",
            "status": "completed",
            "generation_mode": "github_actions_scheduled",
            "symbols_completed": 5,
            "symbols_failed": 0,
            "symbols": [{"symbol": "BTCUSDT", "exchange": "binance"}],
        }],
    }


def _reset_cache():
    main._HOURLY_PUBLISHED_REPORT_CACHE.clear()
    main._HOURLY_PUBLISHED_LAST_GOOD.clear()


def test_hourly_latest_reads_persisted_scheduled_report(monkeypatch):
    _reset_cache()
    calls = []

    def fake_fetch(filename, *, cache_bust=False):
        calls.append((filename, cache_bust))
        return _report() if filename == "latest.json" else _history()

    monkeypatch.setattr(main, "_fetch_hourly_published_file", fake_fetch)
    response = client.get("/api/v1/research/hourly/latest")
    assert response.status_code == 200
    body = response.json()
    assert body["report_type"] == "hourly_market_research"
    assert body["generation_mode"] == "github_actions_scheduled"
    assert body["storage"] == "github_repository"
    assert body["cache_status"] == "fresh"
    assert body["stale"] is False
    assert body["report_source_url"].endswith("/latest.json")
    assert calls == [("latest.json", False)]


def test_hourly_history_reads_persisted_repository_history(monkeypatch):
    _reset_cache()
    calls = []

    def fake_fetch(filename, *, cache_bust=False):
        calls.append(filename)
        return _history()

    monkeypatch.setattr(main, "_fetch_hourly_published_file", fake_fetch)
    response = client.get("/api/v1/research/hourly/history")
    assert response.status_code == 200
    body = response.json()
    assert body["storage"] == "github_repository"
    assert body["retention_runs"] == 24
    assert body["reports"][0]["symbols_completed"] == 5
    assert calls == ["history.json"]


def test_hourly_force_refresh_bypasses_only_the_read_cache(monkeypatch):
    _reset_cache()
    calls = []

    def fake_fetch(filename, *, cache_bust=False):
        calls.append((filename, cache_bust))
        return _report()

    monkeypatch.setattr(main, "_fetch_hourly_published_file", fake_fetch)
    first = client.get("/api/v1/research/hourly/latest")
    cached = client.get("/api/v1/research/hourly/latest")
    forced = client.get("/api/v1/research/hourly/latest?force=true")
    assert first.status_code == cached.status_code == forced.status_code == 200
    assert cached.json()["cache_status"] == "cached"
    assert forced.json()["cache_status"] == "fresh"
    assert calls == [("latest.json", False), ("latest.json", True)]


def test_unavailable_latest_uses_last_successful_report_and_marks_it_stale(monkeypatch):
    _reset_cache()
    latest = _report(status="unavailable", reports=[], generation_mode="github_actions_scheduled")
    latest["errors"] = [{"symbol": "BTCUSDT", "error": "API unavailable"}]
    last_success = _report(status="completed", generation_mode="github_actions_manual")

    def fake_fetch(filename, *, cache_bust=False):
        if filename == "latest.json":
            return latest
        if filename == "last-successful.json":
            return last_success
        raise AssertionError(filename)

    monkeypatch.setattr(main, "_fetch_hourly_published_file", fake_fetch)
    response = client.get("/api/v1/research/hourly/latest")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "stale"
    assert body["stale"] is True
    assert body["generation_mode"] == "github_actions_manual"
    assert body["latest_attempt_status"] == "unavailable"
    assert body["latest_attempt_at"] == latest["generated_at"]
    assert body["report_source_url"].endswith("/last-successful.json")
    assert body["reports"] == last_success["reports"]


def test_archive_fetch_failure_returns_last_good_report_as_stale(monkeypatch):
    _reset_cache()
    monkeypatch.setattr(
        main, "_fetch_hourly_published_file",
        lambda filename, *, cache_bust=False: _report(),
    )
    first = client.get("/api/v1/research/hourly/latest")
    assert first.status_code == 200

    def failed_fetch(filename, *, cache_bust=False):
        raise RuntimeError("GitHub raw archive temporarily unavailable")

    monkeypatch.setattr(main, "_fetch_hourly_published_file", failed_fetch)
    stale = client.get("/api/v1/research/hourly/latest?force=true")
    assert stale.status_code == 200
    body = stale.json()
    assert body["stale"] is True
    assert body["cache_status"] == "stale_fallback"
    assert "temporarily unavailable" in body["fetch_error"]


def test_archive_fetch_failure_without_any_cached_report_returns_503(monkeypatch):
    _reset_cache()
    monkeypatch.setattr(
        main, "_fetch_hourly_published_file",
        lambda filename, *, cache_bust=False: (_ for _ in ()).throw(RuntimeError("archive offline")),
    )
    response = client.get("/api/v1/research/hourly/latest")
    assert response.status_code == 503
    assert response.json()["detail"]["data_status"] == "unavailable"


def test_hourly_research_rejects_unknown_report_name():
    response = client.get("/api/v1/research/hourly/unknown")
    assert response.status_code == 404


def test_published_archive_fetch_validates_contract_and_uses_cache_bust(monkeypatch):
    _reset_cache()
    payload = _report()
    monkeypatch.setenv("GITHUB_RESEARCH_READ_TOKEN", "test-token")
    calls = []

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, traceback):
            return False

        def read(self):
            encoded = base64.b64encode(json.dumps(payload).encode("utf-8")).decode("ascii")
            return json.dumps({"encoding": "base64", "content": encoded}).encode("utf-8")

    def fake_urlopen(request, timeout):
        calls.append((request.full_url, timeout, request.get_header("Cache-control"), request.get_header("Authorization")))
        return Response()

    monkeypatch.setattr(main, "urlopen", fake_urlopen)
    result = main._fetch_hourly_published_file("latest.json", cache_bust=True)
    assert result["report_type"] == "hourly_market_research"
    assert "/contents/docs/research/latest.json?ref=main" in calls[0][0]
    assert calls[0][1] == main.HOURLY_PUBLISHED_REPORT_TIMEOUT_SECONDS
    assert calls[0][2] == "no-cache, no-store"
    assert calls[0][3] == "Bearer test-token"


def test_published_archive_rejects_wrong_hourly_symbol_coverage(monkeypatch):
    payload = _report()
    payload["coverage"] = ["BTCUSDT"]
    monkeypatch.setenv("GITHUB_RESEARCH_READ_TOKEN", "test-token")

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, traceback):
            return False

        def read(self):
            encoded = base64.b64encode(json.dumps(payload).encode("utf-8")).decode("ascii")
            return json.dumps({"encoding": "base64", "content": encoded}).encode("utf-8")

    monkeypatch.setattr(main, "urlopen", lambda request, timeout: Response())
    with pytest.raises(RuntimeError, match="unexpected symbol coverage"):
        main._fetch_hourly_published_file("latest.json")


def test_private_archive_fetch_fails_closed_without_server_side_read_token(monkeypatch):
    monkeypatch.delenv("GITHUB_RESEARCH_READ_TOKEN", raising=False)
    monkeypatch.setattr(
        main, "urlopen",
        lambda request, timeout: (_ for _ in ()).throw(AssertionError("must not make an unauthenticated request")),
    )
    with pytest.raises(RuntimeError, match="GITHUB_RESEARCH_READ_TOKEN is not configured"):
        main._fetch_hourly_published_file("latest.json")
