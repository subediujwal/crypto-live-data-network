from fastapi.testclient import TestClient

import time

from app import main
from app.scan_jobs import ScanJobStore


class FakeWorker:
    def __init__(self):
        self.notifications = 0

    def start(self):
        pass

    def notify(self):
        self.notifications += 1

    def stop(self, timeout=2.0):
        pass


def test_private_scanner_job_api_is_idempotent_and_reports_progress(monkeypatch, tmp_path):
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setenv("APP_ACCESS_USERNAME", "owner")
    monkeypatch.setenv("APP_ACCESS_PASSWORD", "a-strong-test-password")
    monkeypatch.setenv("BINANCE_DATA_ACCESS_ENABLED", "true")
    monkeypatch.setenv("UNIVERSE_SCAN_BINANCE_ENABLED", "true")
    monkeypatch.setattr(main, "BINANCE_DATA_ACCESS_ENABLED", True)
    monkeypatch.setattr(main, "UNIVERSE_SCAN_BINANCE_ENABLED", True)

    store = ScanJobStore(str(tmp_path / "api-jobs.sqlite3"))
    worker = FakeWorker()
    monkeypatch.setattr(main, "_ensure_scan_job_worker", lambda: (store, worker))

    with TestClient(main.app) as client:
        first = client.post(
            "/api/v1/scanner/scan?universe_limit=250",
            headers={"Idempotency-Key": "test-request-1"},
            auth=("owner", "a-strong-test-password"),
        )
        assert first.status_code == 202
        assert first.headers["cache-control"] == "no-store"
        assert first.headers["pragma"] == "no-cache"
        body = first.json()
        assert body["created"] is True
        assert body["state"] == "queued"
        assert worker.notifications == 1

        repeated = client.post(
            "/api/v1/scanner/scan?universe_limit=250",
            headers={"Idempotency-Key": "test-request-1"},
            auth=("owner", "a-strong-test-password"),
        )
        assert repeated.status_code == 202
        assert repeated.json()["created"] is False
        assert repeated.json()["scan_id"] == body["scan_id"]
        assert worker.notifications == 1

        latest = client.get(
            "/api/v1/scanner/latest",
            auth=("owner", "a-strong-test-password"),
        )
        assert latest.status_code == 200
        assert latest.headers["cache-control"] == "no-store"
        assert latest.headers["pragma"] == "no-cache"
        assert latest.json()["scan_id"] == body["scan_id"]

        status = client.get(
            body["status_url"],
            auth=("owner", "a-strong-test-password"),
        )
        assert status.status_code == 200
        assert status.headers["cache-control"] == "no-store"
        assert status.headers["pragma"] == "no-cache"
        assert status.json()["state"] == "queued"
        assert "checkpoint" not in status.json()

        pending_result = client.get(
            f"/api/v1/scanner/scans/{body['scan_id']}/result",
            auth=("owner", "a-strong-test-password"),
        )
        assert pending_result.status_code == 409

        store.claim_next()
        assert store.finish(body["scan_id"], {
            "status": "completed",
            "decision": {"signal": "HOLD", "execution_enabled": False},
        })
        completed_result = client.get(
            f"/api/v1/scanner/scans/{body['scan_id']}/result",
            auth=("owner", "a-strong-test-password"),
        )
        assert completed_result.status_code == 200
        assert completed_result.headers["cache-control"] == "no-store"
        assert completed_result.headers["pragma"] == "no-cache"
        assert completed_result.json()["decision"]["signal"] == "HOLD"



def test_scanner_job_routes_never_cache_auth_or_public_mode_errors(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setenv("APP_ACCESS_USERNAME", "owner")
    monkeypatch.setenv("APP_ACCESS_PASSWORD", "a-strong-test-password")
    with TestClient(main.app) as client:
        unauthorized = client.get("/api/v1/scanner/latest")
        assert unauthorized.status_code == 401
        assert unauthorized.headers["cache-control"] == "no-store"
        assert unauthorized.headers["pragma"] == "no-cache"

    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    monkeypatch.setenv("SCANNER_OWNER_PASSWORD", "owner-test-password-long")
    monkeypatch.setenv("SCANNER_SESSION_SECRET", "test-session-secret-that-is-at-least-32-bytes")
    with TestClient(main.app) as client:
        hidden = client.get("/api/v1/scanner/latest")
        assert hidden.status_code == 401
        assert hidden.headers["cache-control"] == "no-store"
        assert hidden.headers["pragma"] == "no-cache"

def test_scanner_job_api_fails_closed_when_provider_flags_are_disabled(monkeypatch, tmp_path):
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setenv("APP_ACCESS_USERNAME", "owner")
    monkeypatch.setenv("APP_ACCESS_PASSWORD", "a-strong-test-password")
    monkeypatch.setenv("BINANCE_DATA_ACCESS_ENABLED", "false")
    monkeypatch.setenv("UNIVERSE_SCAN_BINANCE_ENABLED", "false")
    budget_middleware = main._find_request_budget_middleware(main.app)
    if budget_middleware is not None:
        budget_middleware._events["spot-durable-scanner-job"].clear()
    store = ScanJobStore(str(tmp_path / "disabled-api-jobs.sqlite3"))
    monkeypatch.setattr(main, "_ensure_scan_job_worker", lambda: (store, FakeWorker()))

    with TestClient(main.app) as client:
        response = client.post(
            "/api/v1/scanner/scan",
            auth=("owner", "a-strong-test-password"),
        )
    assert response.status_code == 503
    assert response.json()["detail"]["live_scan_performed"] is False



def test_scanner_job_api_rejects_active_binance_cooldown_before_queueing(monkeypatch, tmp_path):
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setenv("APP_ACCESS_USERNAME", "owner")
    monkeypatch.setenv("APP_ACCESS_PASSWORD", "a-strong-test-password")
    monkeypatch.setenv("BINANCE_DATA_ACCESS_ENABLED", "true")
    monkeypatch.setenv("UNIVERSE_SCAN_BINANCE_ENABLED", "true")
    monkeypatch.setattr(main, "BINANCE_DATA_ACCESS_ENABLED", True)
    monkeypatch.setattr(main, "UNIVERSE_SCAN_BINANCE_ENABLED", True)

    store = ScanJobStore(str(tmp_path / "cooldown-api-jobs.sqlite3"))
    store.set_provider_cooldown(
        "binance",
        int(time.time() * 1000) + 120_000,
        418,
        "Binance temporary IP restriction",
    )
    worker = FakeWorker()
    monkeypatch.setattr(main, "_ensure_scan_job_worker", lambda: (store, worker))

    with TestClient(main.app) as client:
        response = client.post(
            "/api/v1/scanner/scan",
            auth=("owner", "a-strong-test-password"),
        )

    assert response.status_code == 429
    assert response.headers["retry-after"]
    detail = response.json()["detail"]
    assert detail["status"] == "provider_cooldown_active"
    assert detail["provider"] == "binance_spot"
    assert detail["upstream_status"] == 418
    assert 1 <= detail["retry_after_seconds"] <= 120
    assert detail["live_scan_performed"] is False
    assert store.latest() is None
    assert worker.notifications == 0



def test_scanner_cooldown_endpoint_reports_remaining_time(monkeypatch, tmp_path):
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setenv("APP_ACCESS_USERNAME", "owner")
    monkeypatch.setenv("APP_ACCESS_PASSWORD", "a-strong-test-password")
    store = ScanJobStore(str(tmp_path / "cooldown-status.sqlite3"))
    store.set_provider_cooldown(
        "binance",
        int(time.time() * 1000) + 90_000,
        418,
        "temporary exchange IP restriction",
    )
    monkeypatch.setattr(main, "_ensure_scan_job_worker", lambda: (store, FakeWorker()))

    with TestClient(main.app) as client:
        response = client.get("/api/v1/scanner/cooldown", auth=("owner", "a-strong-test-password"))

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert body["active"] is True
    assert body["provider"] == "binance_spot"
    assert body["upstream_status"] == 418
    assert 1 <= body["retry_after_seconds"] <= 90


def test_scanner_cooldown_endpoint_reports_durability_gate(monkeypatch, tmp_path):
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setenv("APP_ACCESS_USERNAME", "owner")
    monkeypatch.setenv("APP_ACCESS_PASSWORD", "a-strong-test-password")
    monkeypatch.setenv("SCAN_JOB_STORAGE", "sqlite")
    monkeypatch.delenv("SCANNER_COOLDOWN_DURABILITY_CONFIRMED", raising=False)
    store = ScanJobStore(str(tmp_path / "cooldown-durability.sqlite3"))
    monkeypatch.setattr(main, "_ensure_scan_job_worker", lambda: (store, FakeWorker()))

    with TestClient(main.app) as client:
        response = client.get("/api/v1/scanner/cooldown", auth=("owner", "a-strong-test-password"))
    assert response.status_code == 200
    assert response.json()["cooldown_durable"] is False

    monkeypatch.setenv("SCANNER_COOLDOWN_DURABILITY_CONFIRMED", "true")
    with TestClient(main.app) as client:
        confirmed = client.get("/api/v1/scanner/cooldown", auth=("owner", "a-strong-test-password"))
    assert confirmed.status_code == 200
    assert confirmed.json()["cooldown_durable"] is True
