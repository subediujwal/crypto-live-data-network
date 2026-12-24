from starlette.responses import JSONResponse
from starlette.testclient import TestClient
from starlette.applications import Starlette
from starlette.routing import Route

from app.rate_limit import EndpointRateLimitMiddleware, RateLimitRule


def _app():
    async def endpoint(request):
        return JSONResponse({"ok": True})

    application = Starlette(routes=[Route("/limited/item", endpoint), Route("/ordinary", endpoint)])
    return application


def test_selected_route_is_limited_after_configured_number_of_requests():
    application = _app()
    rule = RateLimitRule("test", "/limited/", 2, 60)
    application.add_middleware(EndpointRateLimitMiddleware, rules=(rule,))
    with TestClient(application, client=("192.0.2.10", 12345)) as client:
        assert client.get("/limited/item").status_code == 200
        assert client.get("/limited/item").status_code == 200
        response = client.get("/limited/item")
    assert response.status_code == 429
    assert response.headers["retry-after"] == "60"
    assert response.headers["ratelimit-limit"] == "2"
    assert response.headers["ratelimit-remaining"] == "0"
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["detail"] == "Request rate limit exceeded."


def test_rate_limit_buckets_are_separate_for_each_client():
    application = _app()
    rule = RateLimitRule("test", "/limited/", 1, 60)
    application.add_middleware(EndpointRateLimitMiddleware, rules=(rule,))
    with TestClient(application, client=("192.0.2.11", 12345)) as first:
        assert first.get("/limited/item").status_code == 200
        assert first.get("/limited/item").status_code == 429
    with TestClient(application, client=("192.0.2.12", 12345)) as second:
        assert second.get("/limited/item").status_code == 200


def test_unconfigured_paths_and_methods_are_not_limited():
    application = _app()
    rule = RateLimitRule("test", "/limited/", 1, 60, methods=("POST",))
    application.add_middleware(EndpointRateLimitMiddleware, rules=(rule,))
    with TestClient(application) as client:
        assert client.get("/limited/item").status_code == 200
        assert client.get("/ordinary").status_code == 200


def test_sliding_window_expires_old_requests():
    now = [100.0]
    rule = RateLimitRule("test", "/limited/", 1, 10)
    middleware = EndpointRateLimitMiddleware(_app(), rules=(rule,), clock=lambda: now[0])
    client = "192.0.2.13"
    assert middleware._consume(client, rule) == (True, 0)
    assert middleware._consume(client, rule) == (False, 10)
    now[0] = 110.1
    assert middleware._consume(client, rule) == (True, 0)


def test_state_is_bounded_when_many_clients_visit():
    rule = RateLimitRule("test", "/limited/", 1, 60)
    middleware = EndpointRateLimitMiddleware(_app(), rules=(rule,), max_clients=2)
    for index in range(10):
        assert middleware._consume(f"192.0.2.{index}", rule) == (True, 0)
    assert len(middleware._events) <= 2


def test_default_rules_cover_expensive_routes_and_not_health():
    from app.rate_limit import DEFAULT_RATE_LIMIT_RULES

    paths = {
        (rule.name, rule.path, rule.methods)
        for rule in DEFAULT_RATE_LIMIT_RULES
    }
    assert ("coin-research", "/api/v1/coin-research/", ("GET",)) in paths
    assert ("top-10000-refresh-trigger", "/api/v1/coins/top-market-cap-10000/refresh", ("POST",)) in paths
    assert ("top-10000-snapshot", "/api/v1/coins/top-market-cap-1000", ("GET",)) in paths
    assert all(not rule.matches("/api/v1/health", "GET") for rule in DEFAULT_RATE_LIMIT_RULES)


def test_top_10000_legacy_and_current_routes_share_one_budget():
    from app.rate_limit import DEFAULT_RATE_LIMIT_RULES

    middleware = EndpointRateLimitMiddleware(_app(), rules=DEFAULT_RATE_LIMIT_RULES)
    current = next(rule for rule in DEFAULT_RATE_LIMIT_RULES if rule.path.endswith("top-market-cap-10000"))
    legacy = next(rule for rule in DEFAULT_RATE_LIMIT_RULES if rule.path.endswith("top-market-cap-1000"))
    client = "192.0.2.14"
    assert middleware._consume(client, current) == (True, 0)
    assert middleware._consume(client, current) == (True, 0)
    assert middleware._consume(client, legacy)[0] is False


def test_hourly_cache_reads_are_not_limited_but_force_refresh_is():
    from app.rate_limit import DEFAULT_RATE_LIMIT_RULES

    middleware = EndpointRateLimitMiddleware(_app(), rules=DEFAULT_RATE_LIMIT_RULES)
    path = "/api/v1/research/hourly/latest"
    assert middleware._rule_for(path, "GET", b"") is None
    rule = middleware._rule_for(path, "GET", b"force=true")
    assert rule is not None
    assert middleware._rule_for(path, "GET", b"force=1") is not None
    assert middleware._consume("192.0.2.15", rule) == (True, 0)
    assert middleware._consume("192.0.2.15", rule) == (False, 60)
