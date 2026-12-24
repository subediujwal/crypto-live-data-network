import base64

from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from app.request_budget import (
    DEFAULT_GLOBAL_REQUEST_BUDGETS,
    GlobalRequestBudgetMiddleware,
    GlobalRequestBudgetRule,
    GlobalRequestBudgetState,
)
from app.security import AccessControlMiddleware


def _app():
    async def endpoint(request):
        return JSONResponse({"ok": True})

    return Starlette(routes=[
        Route("/expensive/item", endpoint),
        Route("/analysis/one", endpoint),
        Route("/analysis/two", endpoint),
        Route("/ordinary", endpoint),
    ])


def test_global_budget_is_shared_across_different_client_addresses():
    application = _app()
    rule = GlobalRequestBudgetRule("shared", "/expensive/", 2, 60)
    application.add_middleware(GlobalRequestBudgetMiddleware, rules=(rule,))
    with TestClient(application, client=("198.51.100.10", 12345)) as first:
        assert first.get("/expensive/item").status_code == 200
    with TestClient(application, client=("203.0.113.20", 12345)) as second:
        assert second.get("/expensive/item").status_code == 200
    with TestClient(application, client=("192.0.2.30", 12345)) as third:
        response = third.get("/expensive/item")

    assert response.status_code == 429
    assert response.headers["retry-after"] == "60"
    assert response.headers["ratelimit-limit"] == "2"
    assert response.headers["ratelimit-remaining"] == "0"
    assert response.headers["ratelimit-reset"] == "60"
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["scope"] == "all_visitors_on_this_instance"


def test_related_routes_with_same_name_share_one_budget():
    application = _app()
    rules = (
        GlobalRequestBudgetRule("analysis", "/analysis/one", 1, 60, exact=True),
        GlobalRequestBudgetRule("analysis", "/analysis/two", 1, 60, exact=True),
    )
    application.add_middleware(GlobalRequestBudgetMiddleware, rules=rules)
    with TestClient(application) as client:
        assert client.get("/analysis/one").status_code == 200
        response = client.get("/analysis/two")
    assert response.status_code == 429


def test_budget_sliding_window_expires_old_requests():
    now = [100.0]
    rule = GlobalRequestBudgetRule("test", "/expensive/", 1, 10)
    middleware = GlobalRequestBudgetMiddleware(_app(), rules=(rule,), clock=lambda: now[0])
    assert middleware._consume(rule) == (True, 0, 0)
    assert middleware._consume(rule) == (False, 10, 0)
    now[0] = 110.1
    assert middleware._consume(rule) == (True, 0, 0)


def test_private_access_control_rejects_before_budget_is_consumed(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setenv("APP_ACCESS_USERNAME", "owner")
    monkeypatch.setenv("APP_ACCESS_PASSWORD", "test-password-with-more-than-16-chars")

    application = _app()
    rule = GlobalRequestBudgetRule("shared", "/expensive/", 1, 60)
    # Starlette inserts the most recently added middleware outermost.
    # Access control is added last so unauthenticated requests never consume budget.
    application.add_middleware(GlobalRequestBudgetMiddleware, rules=(rule,))
    application.add_middleware(AccessControlMiddleware)
    token = base64.b64encode(b"owner:test-password-with-more-than-16-chars").decode("ascii")
    with TestClient(application, client=("198.51.100.11", 12345)) as client:
        assert client.get("/expensive/item").status_code == 401
        assert client.get("/expensive/item", headers={"Authorization": f"Basic {token}"}).status_code == 200
        response = client.get("/expensive/item", headers={"Authorization": f"Basic {token}"})
    assert response.status_code == 429


def test_default_budgets_cover_expensive_routes_not_health_or_status():
    expected = {
        ("coin-research", "/api/v1/coin-research/"),
        ("futures-research", "/api/v1/research/binance-futures/"),
        ("analysis-candles", "/api/v1/analysis/binance/"),
        ("analysis-candles", "/api/v1/analysis/multi-timeframe/"),
        ("analysis-candles", "/api/v1/research/summary/"),
        ("analysis-candles", "/assistant/market/"),
        ("coin-directory-search", "/api/v1/coins"),
        ("coinpaprika-top100", "/api/v1/coins/top-market-cap"),
    }
    actual = {(rule.name, rule.path) for rule in DEFAULT_GLOBAL_REQUEST_BUDGETS}
    assert expected.issubset(actual)
    assert all(not rule.matches("/api/v1/health", "GET") for rule in DEFAULT_GLOBAL_REQUEST_BUDGETS)
    assert all(not rule.matches("/api/v1/coins/top-market-cap-10000/status", "GET") for rule in DEFAULT_GLOBAL_REQUEST_BUDGETS)
    assert all(not rule.matches("/api/v1/coins/top-market-cap-10000/refresh", "POST") for rule in DEFAULT_GLOBAL_REQUEST_BUDGETS)



def test_budget_state_exposes_only_aggregate_admitted_and_rejected_metrics():
    now = [100.0]
    rule = GlobalRequestBudgetRule("shared", "/expensive/", 1, 60)
    state = GlobalRequestBudgetState(rules=(rule,), clock=lambda: now[0])
    assert state.consume(rule) == (True, 0, 0)
    assert state.consume(rule) == (False, 60, 0)

    group = state.snapshot()["groups"]["shared"]
    assert group["requests_in_window"] == 1
    assert group["remaining_requests"] == 0
    assert group["admitted_requests_since_start"] == 1
    assert group["rejected_requests_since_start"] == 1
    assert group["retry_after_seconds_if_exhausted"] == 60
    snapshot = state.snapshot()
    assert "client_ip" not in str(snapshot).lower()
    assert all("symbol" not in key.lower() for key in snapshot)
    assert all("symbol" not in key.lower() for key in group)


def test_main_request_budget_metrics_endpoint_is_private_and_authenticated(monkeypatch):
    from app import main as main_module

    client = TestClient(main_module.app)
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    assert client.get("/api/v1/operations/request-budget").status_code == 404

    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setenv("APP_ACCESS_USERNAME", "owner")
    monkeypatch.setenv("APP_ACCESS_PASSWORD", "test-password-with-more-than-16-chars")
    assert client.get("/api/v1/operations/request-budget").status_code == 401

    token = base64.b64encode(b"owner:test-password-with-more-than-16-chars").decode("ascii")
    response = client.get(
        "/api/v1/operations/request-budget",
        headers={"Authorization": f"Basic {token}"},
    )
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert body["scope"] == "all_visitors_on_one_application_process"
    assert "coin-research" in body["groups"]
    assert "admitted_requests_since_start" in body["groups"]["coin-research"]
    assert "limitations" in body
