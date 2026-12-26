import json
import pytest
from fastapi import HTTPException, Response
from starlette.requests import Request

import app.main as main


def _request(headers):
    raw_headers = [(key.lower().encode("latin-1"), value.encode("latin-1")) for key, value in headers.items()]
    return Request({
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "https",
        "path": "/api/v1/scanner/futures/scan",
        "raw_path": b"/api/v1/scanner/futures/scan",
        "query_string": b"",
        "headers": raw_headers,
        "client": ("127.0.0.1", 12345),
        "server": ("crypto-live-data-network-api.onrender.com", 443),
    })


def _enable_route(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_SCAN_ENABLED", True)
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_DATA_USE_CLEARED", True)


def _invoke(request):
    return main.create_usdm_futures_scanner_job(
        request,
        Response(),
        max_pairs=50,
        candle_limit=100,
        request_weight_budget=342,
        benchmark_symbol="BTCUSDT",
    )


def test_scanner_post_rejects_missing_custom_header_before_store(monkeypatch):
    _enable_route(monkeypatch)
    calls = []
    monkeypatch.setattr(main, "_ensure_scan_job_worker", lambda: calls.append("worker"))
    request = _request({"Origin": "https://new-research-market-dashboard.onrender.com"})

    with pytest.raises(HTTPException) as error:
        _invoke(request)

    assert error.value.status_code == 403
    assert calls == []


def test_scanner_post_rejects_unallowlisted_origin_before_store(monkeypatch):
    _enable_route(monkeypatch)
    calls = []
    monkeypatch.setattr(main, "_ensure_scan_job_worker", lambda: calls.append("worker"))
    request = _request({
        "X-Requested-With": "XMLHttpRequest",
        "Origin": "https://evil.example",
        "Sec-Fetch-Site": "cross-site",
    })

    with pytest.raises(HTTPException) as error:
        _invoke(request)

    assert error.value.status_code == 403
    assert calls == []


def test_scanner_post_rejects_cross_site_fetch_metadata(monkeypatch):
    _enable_route(monkeypatch)
    calls = []
    monkeypatch.setattr(main, "_ensure_scan_job_worker", lambda: calls.append("worker"))
    request = _request({
        "X-Requested-With": "XMLHttpRequest",
        "Origin": "https://new-research-market-dashboard.onrender.com",
        "Sec-Fetch-Site": "cross-site",
    })

    with pytest.raises(HTTPException) as error:
        _invoke(request)

    assert error.value.status_code == 403
    assert calls == []


def test_scanner_post_accepts_allowlisted_owner_action_header(monkeypatch):
    _enable_route(monkeypatch)
    calls = []

    class Store:
        def get_provider_cooldown(self, provider):
            assert provider == "binance_futures"
            return None

        def create_or_get(self, payload, request_key=None):
            calls.append((payload, request_key))
            return {
                "scan_id": "00000000-0000-4000-8000-000000000001",
                "scanner_type": "binance_usdm_futures",
                "state": "queued",
            }, False

    class Worker:
        def notify(self):
            raise AssertionError("existing idempotent job should not notify worker")

    monkeypatch.setattr(main, "_ensure_scan_job_worker", lambda: (Store(), Worker()))
    request = _request({
        "X-Requested-With": "XMLHttpRequest",
        "Origin": "https://new-research-market-dashboard.onrender.com",
        "Sec-Fetch-Site": "same-site",
    })
    result = json.loads(_invoke(request).body)

    assert result["scanner_type"] == "binance_usdm_futures"
    assert result["created"] is False
    assert len(calls) == 1
