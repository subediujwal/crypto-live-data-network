import json
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from starlette.responses import Response

import app.main as main


def _request(headers=None):
    return SimpleNamespace(headers={"X-Requested-With": "XMLHttpRequest", **(headers or {})})


def _call_route(request=None, response=None, **overrides):
    values = {
        "max_pairs": 50,
        "candle_limit": 100,
        "request_weight_budget": 342,
        "benchmark_symbol": "BTCUSDT",
    }
    values.update(overrides)
    return main.create_usdm_futures_scanner_job(
        request or _request(),
        response or Response(),
        **values,
    )


def test_futures_scan_route_is_hidden_in_public_mode(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_SCAN_ENABLED", True)
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_DATA_USE_CLEARED", True)
    monkeypatch.setattr(main, "_ensure_scan_job_worker", lambda: (_ for _ in ()).throw(AssertionError("must not start worker")))
    with pytest.raises(HTTPException) as error:
        _call_route()
    assert error.value.status_code == 404


def test_futures_scan_route_stays_disabled_without_both_explicit_gates(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_SCAN_ENABLED", True)
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_DATA_USE_CLEARED", False)
    monkeypatch.setattr(main, "_ensure_scan_job_worker", lambda: (_ for _ in ()).throw(AssertionError("must not start worker")))
    with pytest.raises(HTTPException) as error:
        _call_route()
    assert error.value.status_code == 503
    assert error.value.detail["live_scan_performed"] is False


def test_futures_scan_route_queues_private_job_with_bounded_payload(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_SCAN_ENABLED", True)
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_DATA_USE_CLEARED", True)

    class Store:
        def __init__(self):
            self.payload = None
            self.request_key = None

        def create_or_get(self, payload, request_key=None):
        def get_provider_cooldown(self, provider):
            assert provider == "binance_futures"
            return None

            self.payload = payload
            self.request_key = request_key
            return {"scan_id": "12345678-1234-1234-1234-123456789abc", "state": "queued"}, True

    class Worker:
        notified = False

        def notify(self):
            self.notified = True

    store, worker = Store(), Worker()
    monkeypatch.setattr(main, "_ensure_scan_job_worker", lambda: (store, worker))
    response = Response()
    result = _call_route(
        request=_request({"Idempotency-Key": "futures-scan-001"}),
        response=response,
        max_pairs=100,
        candle_limit=100,
        request_weight_budget=642,
        benchmark_symbol="btcusdt",
    )

    result = json.loads(result.body)
    assert result["created"] is True
    assert result["status_url"] == "/api/v1/scanner/scans/12345678-1234-1234-1234-123456789abc"
    assert store.payload == {
        "scanner_type": "binance_usdm_futures",
        "max_pairs": 100,
        "candle_limit": 100,
        "request_weight_budget": 642,
        "benchmark_symbol": "BTCUSDT",
    }
    assert store.request_key == "binance_usdm_futures:futures-scan-001"
    assert worker.notified is True
    assert response.headers["Cache-Control"] == "no-store"


@pytest.mark.parametrize("benchmark", ["BTCUSD", "BTCUSDT;DROP", "BTCUSDT/ETHUSDT"])
def test_futures_scan_route_rejects_invalid_benchmark_symbol(monkeypatch, benchmark):
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_SCAN_ENABLED", True)
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_DATA_USE_CLEARED", True)
    monkeypatch.setattr(main, "_ensure_scan_job_worker", lambda: (_ for _ in ()).throw(AssertionError("must not start worker")))
    with pytest.raises(HTTPException) as error:
        _call_route(benchmark_symbol=benchmark)
    assert error.value.status_code == 422


def test_durable_worker_dispatches_futures_payload_to_private_runner(monkeypatch):
    captured = {}
    expected = {"scanner_type": "binance_usdm_futures", "status": "partial"}

    def fake_runner(payload, checkpoint, save_checkpoint, *, adapter):
        captured.update(payload=payload, checkpoint=checkpoint, callback=save_checkpoint, adapter=adapter)
        return expected

    monkeypatch.setattr(main, "run_usdm_futures_scan_job", fake_runner)
    payload = {"scanner_type": "binance_usdm_futures", "max_pairs": 50}
    checkpoint = {"schema_version": 1}
    callback = lambda *_: None
    result = main._run_durable_scan_job(payload, checkpoint, callback)
    assert result is expected
    assert captured == {
        "payload": payload,
        "checkpoint": checkpoint,
        "callback": callback,
        "adapter": main.binance_futures_research_adapter,
    }


def test_durable_worker_preserves_existing_spot_job_dispatch(monkeypatch):
    expected = {"status": "complete"}
    captured = {}

    def fake_spot(**kwargs):
        captured.update(kwargs)
        return expected

    monkeypatch.setattr(main, "_analyze_market_universe_impl", fake_spot)
    payload = {
        "quote_asset": "USDT",
        "min_quote_volume": 1_000_000,
        "max_deep_candidates": 100,
        "universe_limit": 500,
    }
    checkpoint = {"schema_version": 1}
    callback = lambda *_: None
    result = main._run_durable_scan_job(payload, checkpoint, callback)
    assert result is expected
    assert captured["quote_asset"] == "USDT"
    assert captured["job_checkpoint"] is checkpoint
    assert captured["checkpoint_callback"] is callback



def test_futures_job_status_and_result_are_hidden_when_data_use_gate_is_revoked(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_SCAN_ENABLED", False)
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_DATA_USE_CLEARED", False)

    class Store:
        def latest(self):
            return {"scan_id": "12345678-1234-1234-1234-123456789abc", "scanner_type": "binance_usdm_futures"}

        def get(self, scan_id):
            return {"scan_id": scan_id, "scanner_type": "binance_usdm_futures"}

        def get_result(self, scan_id):
            raise AssertionError("result must not be read after data-use gate is revoked")

    monkeypatch.setattr(main, "_ensure_scan_job_worker", lambda: (Store(), object()))
    with pytest.raises(HTTPException) as latest_error:
        main.get_latest_scanner_job(Response())
    assert latest_error.value.status_code == 404

    with pytest.raises(HTTPException) as status_error:
        main.get_scanner_job("12345678-1234-1234-1234-123456789abc", Response())
    assert status_error.value.status_code == 404

    with pytest.raises(HTTPException) as result_error:
        main.get_scanner_job_result("12345678-1234-1234-1234-123456789abc")
    assert result_error.value.status_code == 404


def test_spot_job_status_remains_available_when_futures_gate_is_off(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_SCAN_ENABLED", False)
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_DATA_USE_CLEARED", False)

    class Store:
        def latest(self):
            return {"scan_id": "12345678-1234-1234-1234-123456789abc", "scanner_type": "spot"}

    monkeypatch.setattr(main, "_ensure_scan_job_worker", lambda: (Store(), object()))
    result = main.get_latest_scanner_job(Response())
    assert result["scanner_type"] == "spot"



def test_cors_allows_private_futures_job_headers_only_for_existing_dashboard_origins():
    cors = next(item for item in main.app.user_middleware if item.cls.__name__ == "CORSMiddleware")
    assert "POST" in cors.kwargs["allow_methods"]
    assert "Authorization" in cors.kwargs["allow_headers"]
    assert "Idempotency-Key" in cors.kwargs["allow_headers"]
    assert "X-Requested-With" in cors.kwargs["allow_headers"]
    assert cors.kwargs["allow_credentials"] is False
    assert set(cors.kwargs["allow_origins"]) == {
        "https://new-research-market-dashboard.onrender.com",
        "http://localhost:5173",
    }


def test_scanner_idempotency_keys_are_scoped_by_scanner_type():
    spot = main._namespaced_scanner_request_key("spot", "same-key")
    futures = main._namespaced_scanner_request_key("binance_usdm_futures", "same-key")
    assert spot == "spot:same-key"
    assert futures == "binance_usdm_futures:same-key"
    assert spot != futures
    assert main._namespaced_scanner_request_key("spot", None) is None
    with pytest.raises(ValueError):
        main._namespaced_scanner_request_key("unknown", "same-key")


@pytest.mark.parametrize(("pairs", "expected_budget"), [(1, 48), (50, 342), (100, 642)])
def test_futures_scan_route_derives_default_weight_budget_from_pair_count(monkeypatch, pairs, expected_budget):
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_SCAN_ENABLED", True)
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_DATA_USE_CLEARED", True)

    class Store:
        payload = None

        def create_or_get(self, payload, request_key=None):
        def get_provider_cooldown(self, provider):
            assert provider == "binance_futures"
            return None

            self.payload = payload
            return {"scan_id": "12345678-1234-1234-1234-123456789abc", "state": "queued"}, False

    class Worker:
        def notify(self):
            raise AssertionError("an idempotent existing job must not notify")

    store = Store()
    monkeypatch.setattr(main, "_ensure_scan_job_worker", lambda: (store, Worker()))
    result = _call_route(max_pairs=pairs, request_weight_budget=None)
    json.loads(result.body)
    assert store.payload["request_weight_budget"] == expected_budget


def test_futures_cooldown_route_is_hidden_in_public_mode(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_SCAN_ENABLED", True)
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_DATA_USE_CLEARED", True)
    monkeypatch.setattr(main, "_require_scan_job_store", lambda: pytest.fail("must not access storage"))
    with pytest.raises(HTTPException) as error:
        main.get_usdm_futures_provider_cooldown(Response())
    assert error.value.status_code == 404


def test_futures_cooldown_route_requires_both_owner_data_use_gates(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_SCAN_ENABLED", True)
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_DATA_USE_CLEARED", False)
    monkeypatch.setattr(main, "_require_scan_job_store", lambda: pytest.fail("must not access storage"))
    with pytest.raises(HTTPException) as error:
        main.get_usdm_futures_provider_cooldown(Response())
    assert error.value.status_code == 503
    assert error.value.detail["status"] == "provider_access_disabled"


def test_futures_cooldown_route_reports_persisted_retry_after_without_upstream_call(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_SCAN_ENABLED", True)
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_DATA_USE_CLEARED", True)
    now = 1_800_000_000

    class Store:
        def get_provider_cooldown(self, provider):
            assert provider == "binance_futures"
            return {
                "cooldown_until_ms": int((now + 125) * 1000),
                "status_code": 418,
            }

    monkeypatch.setattr(main.time, "time", lambda: now)
    monkeypatch.setattr(main, "_require_scan_job_store", lambda: (Store(), None))
    response = Response()
    result = main.get_usdm_futures_provider_cooldown(response)
    assert result == {
        "active": True,
        "retry_after_seconds": 125,
        "upstream_status": 418,
        "provider": "binance_usdm_futures",
    }
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers["Pragma"] == "no-cache"


def test_futures_cooldown_route_returns_inactive_when_no_cooldown_is_saved(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_SCAN_ENABLED", True)
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_DATA_USE_CLEARED", True)

    class Store:
        def get_provider_cooldown(self, provider):
            assert provider == "binance_futures"
            return None

    monkeypatch.setattr(main, "_require_scan_job_store", lambda: (Store(), None))
    result = main.get_usdm_futures_provider_cooldown(Response())
    assert result == {
        "active": False,
        "retry_after_seconds": 0,
        "provider": "binance_usdm_futures",
    }


def test_futures_cooldown_route_fails_closed_when_store_is_unavailable(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_SCAN_ENABLED", True)
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_DATA_USE_CLEARED", True)
    monkeypatch.setattr(
        main,
        "_require_scan_job_store",
        lambda: (_ for _ in ()).throw(HTTPException(status_code=503, detail="storage unavailable")),
    )
    with pytest.raises(HTTPException) as error:
        main.get_usdm_futures_provider_cooldown(Response())
    assert error.value.status_code == 503


def test_scanner_post_csrf_accepts_same_origin_and_rejects_unlisted_cross_origin():
    same_origin = SimpleNamespace(
        headers={"X-Requested-With": "XMLHttpRequest", "Origin": "https://api.example"},
        url=SimpleNamespace(scheme="https", netloc="api.example"),
    )
    main._require_scanner_post_csrf(same_origin)

    cross_origin = SimpleNamespace(
        headers={"X-Requested-With": "XMLHttpRequest", "Origin": "https://evil.example"},
        url=SimpleNamespace(scheme="https", netloc="api.example"),
    )
    with pytest.raises(HTTPException) as error:
        main._require_scanner_post_csrf(cross_origin)
    assert error.value.status_code == 403


def test_futures_scan_route_rejects_active_persisted_cooldown_before_queueing(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_SCAN_ENABLED", True)
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_DATA_USE_CLEARED", True)
    now = 1_800_000_000
    monkeypatch.setattr(main.time, "time", lambda: now)

    class Store:
        def get_provider_cooldown(self, provider):
            assert provider == "binance_futures"
            return {"cooldown_until_ms": (now + 45) * 1000, "status_code": 418}

        def create_or_get(self, *args, **kwargs):
            pytest.fail("active provider cooldown must reject before job creation")

    class Worker:
        def notify(self):
            pytest.fail("active provider cooldown must not notify the worker")

    monkeypatch.setattr(main, "_ensure_scan_job_worker", lambda: (Store(), Worker()))
    with pytest.raises(HTTPException) as error:
        _call_route()
    assert error.value.status_code == 429
    assert error.value.detail["status"] == "provider_cooldown_active"
    assert error.value.detail["retry_after_seconds"] == 45
    assert error.value.detail["upstream_status"] == 418
    assert error.value.detail["live_scan_performed"] is False
    assert error.value.headers["Retry-After"] == "45"


def test_futures_scan_route_fails_closed_when_cooldown_storage_cannot_be_read(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_SCAN_ENABLED", True)
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_DATA_USE_CLEARED", True)

    class Store:
        def get_provider_cooldown(self, provider):
            raise RuntimeError("database unavailable")

        def create_or_get(self, *args, **kwargs):
            pytest.fail("must not queue without verified cooldown state")

    monkeypatch.setattr(main, "_ensure_scan_job_worker", lambda: (Store(), object()))
    with pytest.raises(HTTPException) as error:
        _call_route()
    assert error.value.status_code == 503
    assert error.value.detail["status"] == "provider_cooldown_state_unavailable"
    assert error.value.detail["live_scan_performed"] is False


def test_futures_scan_route_fails_closed_on_malformed_cooldown_state(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_SCAN_ENABLED", True)
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_DATA_USE_CLEARED", True)

    class Store:
        def get_provider_cooldown(self, provider):
            return {"cooldown_until_ms": "not-a-timestamp", "status_code": 418}

        def create_or_get(self, *args, **kwargs):
            pytest.fail("must not queue with malformed cooldown state")

    monkeypatch.setattr(main, "_ensure_scan_job_worker", lambda: (Store(), object()))
    with pytest.raises(HTTPException) as error:
        _call_route()
    assert error.value.status_code == 503
    assert error.value.detail["status"] == "provider_cooldown_state_invalid"
