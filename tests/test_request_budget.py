import base64

from fastapi.testclient import TestClient

from app import main as main_module
from app import request_budget as budget_module
from app.main import app
from app.request_budget import RequestBudget, classify_request

client = TestClient(app)


class Clock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


def test_token_bucket_rejects_and_refills_with_retry_after():
    clock = Clock()
    budget = RequestBudget({"small": (2, 10)}, clock=clock)
    assert budget.consume("small") == (True, 0)
    assert budget.consume("small") == (True, 0)
    admitted, retry_after = budget.consume("small")
    assert admitted is False
    assert retry_after == 5
    clock.advance(5)
    assert budget.consume("small") == (True, 0)
    metrics = budget.snapshot()["groups"]["small"]
    assert metrics["admitted_requests"] == 3
    assert metrics["rejected_requests"] == 1


def test_classifier_uses_fixed_groups_and_excludes_adapter_managed_routes():
    assert classify_request("/api/v1/coin-research/123") == "coin_research"
    assert classify_request("/api/v1/research/hourly/latest") is None
    assert classify_request("/api/v1/research/hourly/latest", b"force=true") is None
    assert classify_request("/api/v1/coins/top-market-cap-10000/status") is None
    assert classify_request("/api/v1/coins/top-market-cap-10000/refresh") is None
    assert classify_request("/api/v1/operations/request-budget") is None
    assert classify_request("/api/v1/coin-research/123", b"symbol=secret") == "coin_research"


def test_expensive_route_returns_429_and_retry_after_without_using_client_ip(monkeypatch):
    budget = RequestBudget({"coin_research": (1, 60)})
    monkeypatch.setattr(budget_module, "REQUEST_BUDGET", budget)
    monkeypatch.setattr(main_module.coinlore_adapter, "get_coin_research", lambda _coin_id: {
        "coin_id": "123", "data_status": "partial", "sections": {},
    })

    first = client.get("/api/v1/coin-research/123", headers={"X-Forwarded-For": "198.51.100.1"})
    second = client.get("/api/v1/coin-research/456", headers={"X-Forwarded-For": "203.0.113.2"})
    assert first.status_code == 200
    assert second.status_code == 429
    assert second.headers["retry-after"] == "60"
    body = second.json()["detail"]
    assert body["budget_group"] == "coin_research"
    assert body["budget_scope"] == "all visitors on this application process"
    assert budget.snapshot()["groups"]["coin_research"]["rejected_requests"] == 1


def test_status_and_cache_only_snapshot_reads_are_not_budgeted(monkeypatch):
    budget = RequestBudget({"coin_research": (1, 60)})
    monkeypatch.setattr(budget_module, "REQUEST_BUDGET", budget)
    monkeypatch.setattr(main_module.coinlore_adapter, "refresh_status", lambda: {
        "status": "idle", "pages_completed": 0, "pages_total": 100,
    })
    monkeypatch.setattr(main_module.coinlore_adapter, "get_cached_top_market_cap", lambda: None)
    assert client.get("/api/v1/coins/top-market-cap-10000/status").status_code == 200
    assert client.get("/api/v1/coins/top-market-cap-10000").status_code == 202
    assert budget.snapshot()["groups"]["coin_research"]["admitted_requests"] == 0


def test_request_budget_metrics_are_private_and_report_process_scope(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    assert client.get("/api/v1/operations/request-budget").status_code == 404

    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setenv("APP_ACCESS_USERNAME", "owner")
    monkeypatch.setenv("APP_ACCESS_PASSWORD", "correct-horse-battery-staple-2026")
    assert client.get("/api/v1/operations/request-budget").status_code == 401
    token = base64.b64encode(b"owner:correct-horse-battery-staple-2026").decode("ascii")
    response = client.get(
        "/api/v1/operations/request-budget",
        headers={"Authorization": f"Basic {token}"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["scope"] == "single_application_process_shared_by_all_visitors"
    assert "coin_research" in body["groups"]
    assert any("reset" in item for item in body["limitations"])


def test_hourly_force_refresh_requires_private_mode(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    called = []
    monkeypatch.setattr(main_module, "_generate_hourly_research_snapshot", lambda: called.append(True) or {})
    response = client.get("/api/v1/research/hourly/latest?force=true")
    assert response.status_code == 403
    assert called == []



def test_hourly_latest_budget_applies_only_to_cold_generation(monkeypatch):
    budget = RequestBudget({"hourly_latest": (1, 60)})
    monkeypatch.setattr(budget_module, "REQUEST_BUDGET", budget)
    monkeypatch.setattr(main_module, "REQUEST_BUDGET", budget)
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    monkeypatch.setattr(main_module, "_hourly_research_cache", {"cached_at": 0.0, "report": None})
    monkeypatch.setattr(main_module, "_hourly_research_history", [])
    monkeypatch.setattr(main_module, "_hourly_research_history_entry", lambda _report: {})
    monkeypatch.setattr(main_module, "_generate_hourly_research_snapshot", lambda: {
        "generated_at": "2026-12-25T00:00:00+00:00",
        "status": "completed", "reports": [], "errors": [], "cache_ttl_seconds": 1,
    })

    first = client.get("/api/v1/research/hourly/latest")
    cached = client.get("/api/v1/research/hourly/latest")
    main_module._hourly_research_cache["cached_at"] = main_module.time.monotonic() - 2
    cold_retry = client.get("/api/v1/research/hourly/latest")

    assert first.status_code == 200
    assert cached.status_code == 200
    assert cached.json()["cache_status"] == "cached"
    assert cold_retry.status_code == 429
    assert cold_retry.headers["retry-after"] == "60"
