import base64

import pytest

from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from app.request_budget import (
    DEFAULT_GLOBAL_REQUEST_BUDGETS,
    GlobalRequestBudgetMiddleware,
    GlobalRequestBudgetRule,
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
        ("market-universe-scan", "/api/v1/research/universe/scan"),
        ("market-universe-analysis", "/api/v1/research/universe/analyze"),
        ("spot-durable-scanner-job", "/api/v1/scanner/scan"),
        ("market-signal", "/api/v1/analysis/signal/"),
        ("analysis-candles", "/api/v1/analysis/binance/"),
        ("analysis-candles", "/api/v1/analysis/multi-timeframe/"),
        ("analysis-candles", "/api/v1/research/summary/"),
        ("analysis-candles", "/assistant/market/"),
        ("analyst-report", "/api/v1/analysis/analyst/"),
        ("coin-directory-search", "/api/v1/coins"),
        ("coin-directory-resolve", "/api/v1/coins/resolve"),
        ("coinpaprika-top100", "/api/v1/coins/top-market-cap"),
    }
    actual = {(rule.name, rule.path) for rule in DEFAULT_GLOBAL_REQUEST_BUDGETS}
    assert expected.issubset(actual)
    assert all(not rule.matches("/api/v1/health", "GET") for rule in DEFAULT_GLOBAL_REQUEST_BUDGETS)
    assert all(not rule.matches("/api/v1/coins/top-market-cap-10000/status", "GET") for rule in DEFAULT_GLOBAL_REQUEST_BUDGETS)
    assert all(not rule.matches("/api/v1/coins/top-market-cap-10000/refresh", "POST") for rule in DEFAULT_GLOBAL_REQUEST_BUDGETS)



def test_snapshot_tracks_current_window_and_cumulative_counts():
    rule = GlobalRequestBudgetRule("shared", "/expensive/", 1, 60)
    middleware = GlobalRequestBudgetMiddleware(_app(), rules=(rule,))
    assert middleware._consume(rule) == (True, 0, 0)
    assert middleware._consume(rule)[0] is False

    snapshot = middleware.snapshot()
    budget = snapshot["budgets"]["shared"]
    assert snapshot["scope"] == "all_visitors_on_this_instance"
    assert snapshot["process_local"] is True
    assert budget["requests_in_window"] == 1
    assert budget["allowed_total"] == 1
    assert budget["rejected_total"] == 1


def test_new_middleware_instance_starts_with_empty_process_local_state():
    rule = GlobalRequestBudgetRule("shared", "/expensive/", 1, 60)
    first = GlobalRequestBudgetMiddleware(_app(), rules=(rule,))
    assert first._consume(rule)[0] is True
    assert first._consume(rule)[0] is False

    restarted = GlobalRequestBudgetMiddleware(_app(), rules=(rule,))
    assert restarted._consume(rule) == (True, 0, 0)
    assert restarted.snapshot()["budgets"]["shared"]["allowed_total"] == 1


def test_snapshot_prunes_expired_events():
    now = [100.0]
    rule = GlobalRequestBudgetRule("shared", "/expensive/", 1, 10)
    middleware = GlobalRequestBudgetMiddleware(_app(), rules=(rule,), clock=lambda: now[0])
    middleware._consume(rule)
    now[0] = 110.1

    snapshot = middleware.snapshot()

    assert snapshot["budgets"]["shared"]["requests_in_window"] == 0
    assert snapshot["budgets"]["shared"]["allowed_total"] == 1


def test_rules_sharing_a_budget_must_have_matching_limits():
    rules = (
        GlobalRequestBudgetRule("shared", "/one/", 2, 60),
        GlobalRequestBudgetRule("shared", "/two/", 3, 60),
    )
    with pytest.raises(ValueError):
        GlobalRequestBudgetMiddleware(_app(), rules=rules)

def test_private_only_budget_rule_is_not_consumed_in_public_mode(monkeypatch):
    rule = GlobalRequestBudgetRule("private-analyst", "/analyst/", 3, 60, private_only=True)
    middleware = GlobalRequestBudgetMiddleware(_app(), rules=(rule,))

    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    assert middleware._rule_for("/analyst/BTCUSDT", "GET") is None

    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    assert middleware._rule_for("/analyst/BTCUSDT", "GET") == rule



def test_analyst_report_budget_is_private_only_and_bounded():
    rule = next(rule for rule in DEFAULT_GLOBAL_REQUEST_BUDGETS if rule.name == "analyst-report")
    assert rule.path == "/api/v1/analysis/analyst/"
    assert rule.limit == 3
    assert rule.window_seconds == 60
    assert rule.private_only is True


def test_market_universe_scan_budget_is_private_post_only_and_bounded(monkeypatch):
    rule = next(rule for rule in DEFAULT_GLOBAL_REQUEST_BUDGETS if rule.name == "market-universe-scan")
    assert rule.path == "/api/v1/research/universe/scan"
    assert rule.limit == 10
    assert rule.window_seconds == 60
    assert rule.methods == ("POST",)
    assert rule.exact is True
    assert rule.private_only is True
    assert rule.matches("/api/v1/research/universe/scan", "POST")
    assert not rule.matches("/api/v1/research/universe/analyze", "POST")

    middleware = GlobalRequestBudgetMiddleware(_app())
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    assert middleware._rule_for("/api/v1/research/universe/scan", "POST") is None
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    assert middleware._rule_for("/api/v1/research/universe/scan", "POST") == rule


def test_market_universe_analysis_budget_is_separate_and_tighter():
    rule = next(rule for rule in DEFAULT_GLOBAL_REQUEST_BUDGETS if rule.name == "market-universe-analysis")
    assert rule.path == "/api/v1/research/universe/analyze"
    assert rule.limit == 2
    assert rule.window_seconds == 300
    assert rule.methods == ("POST",)
    assert rule.exact is True
    assert rule.private_only is True
    assert rule.matches("/api/v1/research/universe/analyze", "POST")
    assert not rule.matches("/api/v1/research/universe/scan", "POST")
    assert not rule.matches("/api/v1/research/universe/analyze", "GET")



def test_spot_durable_scanner_job_budget_is_private_post_only_and_bounded(monkeypatch):
    rule = next(rule for rule in DEFAULT_GLOBAL_REQUEST_BUDGETS if rule.name == "spot-durable-scanner-job")
    assert rule.path == "/api/v1/scanner/scan"
    assert rule.limit == 5
    assert rule.window_seconds == 300
    assert rule.methods == ("POST",)
    assert rule.exact is True
    assert rule.private_only is True
    assert rule.matches("/api/v1/scanner/scan", "POST")
    assert not rule.matches("/api/v1/scanner/latest", "GET")
    assert not rule.matches("/api/v1/scanner/scan/extra", "POST")

    middleware = GlobalRequestBudgetMiddleware(_app())
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    assert middleware._rule_for("/api/v1/scanner/scan", "POST") is None
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    assert middleware._rule_for("/api/v1/scanner/scan", "POST") == rule

def test_spot_and_futures_durable_scans_have_independent_private_budgets(monkeypatch):
    rules = {rule.path: rule for rule in DEFAULT_GLOBAL_REQUEST_BUDGETS
             if rule.name in {"spot-durable-scanner-job", "futures-durable-scanner-job"}}
    assert set(rules) == {
        "/api/v1/scanner/scan",
        "/api/v1/scanner/futures/scan",
    }
    spot = rules["/api/v1/scanner/scan"]
    futures = rules["/api/v1/scanner/futures/scan"]
    assert spot.name == "spot-durable-scanner-job"
    assert futures.name == "futures-durable-scanner-job"
    assert (spot.limit, spot.window_seconds) == (5, 300)
    assert (futures.limit, futures.window_seconds) == (2, 300)
    assert all(rule.methods == ("POST",) and rule.exact and rule.private_only
               for rule in (spot, futures))

    middleware = GlobalRequestBudgetMiddleware(_app())
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    assert middleware._rule_for(spot.path, "POST") == spot
    assert middleware._rule_for(futures.path, "POST") == futures

    # Exhausting the Spot allowance must not consume the Futures allowance.
    assert all(middleware._consume(spot)[0] for _ in range(spot.limit))
    assert middleware._consume(spot)[0] is False
    assert middleware._consume(futures)[0] is True
    assert middleware._consume(futures)[0] is True
    assert middleware._consume(futures)[0] is False



def test_private_memory_request_budgets_are_private_and_method_specific(monkeypatch):
    rules = {rule.name: rule for rule in DEFAULT_GLOBAL_REQUEST_BUDGETS
             if rule.name.startswith("private-memory-")}
    assert set(rules) == {"private-memory-read", "private-memory-search", "private-memory-write"}
    assert rules["private-memory-read"].limit == 30
    assert rules["private-memory-read"].private_only
    assert rules["private-memory-search"].limit == 30
    assert rules["private-memory-search"].methods == ("POST",)
    assert rules["private-memory-search"].exact
    assert rules["private-memory-search"].private_only
    assert rules["private-memory-write"].limit == 12
    assert rules["private-memory-write"].methods == ("POST", "PATCH", "DELETE")
    assert rules["private-memory-write"].private_only
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    middleware = GlobalRequestBudgetMiddleware(_app())
    assert middleware._rule_for("/api/v1/private-memory/entries", "GET") is None
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    assert middleware._rule_for("/api/v1/private-memory/entries", "GET") == rules["private-memory-read"]
    assert middleware._rule_for("/api/v1/private-memory/search", "POST") == rules["private-memory-search"]
    assert middleware._rule_for("/api/v1/private-memory/entries/abc", "PATCH") == rules["private-memory-write"]
