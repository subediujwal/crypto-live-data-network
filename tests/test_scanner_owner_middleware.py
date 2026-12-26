import asyncio

from app.scanner_auth import create_scanner_session
from app.security import AccessControlMiddleware


SESSION_SECRET = "test-scanner-session-secret-with-more-than-32-characters"
OWNER_PASSWORD = "test-owner-password-that-is-long-enough"


def _invoke_middleware(monkeypatch, path, *, method="GET", query=b"", headers=(), configure=True):
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    if configure:
        monkeypatch.setenv("SCANNER_SESSION_SECRET", SESSION_SECRET)
        monkeypatch.setenv("SCANNER_OWNER_PASSWORD", OWNER_PASSWORD)
    called = []

    async def downstream(scope, receive, send):
        called.append(True)
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})

    middleware = AccessControlMiddleware(downstream)
    messages = []
    scope = {
        "type": "http",
        "method": method,
        "path": path,
        "query_string": query,
        "headers": list(headers),
        "client": ("203.0.113.10", 12345),
        "scheme": "https",
        "server": ("crypto-live-data-network-api.onrender.com", 443),
    }

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message):
        messages.append(message)

    asyncio.run(middleware(scope, receive, send))
    return messages, called


def _status(messages):
    return next(message["status"] for message in messages if message["type"] == "http.response.start")


def test_anonymous_scanner_route_is_denied(monkeypatch):
    messages, called = _invoke_middleware(monkeypatch, "/api/v1/scanner/cooldown")
    assert _status(messages) == 401
    assert not called


def test_valid_owner_cookie_allows_scanner_read(monkeypatch):
    token = create_scanner_session(secret=SESSION_SECRET)
    messages, called = _invoke_middleware(
        monkeypatch,
        "/api/v1/scanner/cooldown",
        headers=[(b"cookie", f"cldn_scanner_session={token}".encode())],
    )
    assert _status(messages) == 200
    assert called


def test_expired_owner_cookie_is_denied(monkeypatch):
    expired = create_scanner_session(secret=SESSION_SECRET, now=1_000, ttl_seconds=60)
    messages, called = _invoke_middleware(
        monkeypatch,
        "/api/v1/scanner/latest",
        headers=[(b"cookie", f"cldn_scanner_session={expired}".encode())],
    )
    assert _status(messages) == 401
    assert not called


def test_owner_mutation_requires_cookie_and_same_origin_header(monkeypatch):
    token = create_scanner_session(secret=SESSION_SECRET)
    cookie = (b"cookie", f"cldn_scanner_session={token}".encode())
    messages, called = _invoke_middleware(
        monkeypatch,
        "/api/v1/scanner/scan",
        method="POST",
        headers=[cookie],
    )
    assert _status(messages) == 403
    assert not called


def test_owner_mutation_accepts_same_origin_cookie_request(monkeypatch):
    token = create_scanner_session(secret=SESSION_SECRET)
    messages, called = _invoke_middleware(
        monkeypatch,
        "/api/v1/scanner/scan",
        method="POST",
        headers=[
            (b"cookie", f"cldn_scanner_session={token}".encode()),
            (b"host", b"crypto-live-data-network-api.onrender.com"),
            (b"origin", b"https://crypto-live-data-network-api.onrender.com"),
            (b"x-requested-with", b"XMLHttpRequest"),
            (b"sec-fetch-site", b"same-origin"),
        ],
    )
    assert _status(messages) == 200
    assert called


def test_public_dashboard_and_non_forced_hourly_report_stay_public(monkeypatch):
    dashboard, dashboard_called = _invoke_middleware(monkeypatch, "/")
    hourly, hourly_called = _invoke_middleware(
        monkeypatch, "/api/v1/research/hourly/latest", query=b"force=false"
    )
    assert _status(dashboard) == 200 and dashboard_called
    assert _status(hourly) == 200 and hourly_called


def test_forced_hourly_refresh_requires_owner_session(monkeypatch):
    messages, called = _invoke_middleware(
        monkeypatch, "/api/v1/research/hourly/latest", query=b"force=true"
    )
    assert _status(messages) == 401
    assert not called


def test_owner_auth_fails_closed_when_secret_is_missing(monkeypatch):
    monkeypatch.delenv("SCANNER_SESSION_SECRET", raising=False)
    messages, called = _invoke_middleware(monkeypatch, "/api/v1/scanner/latest", configure=False)
    assert _status(messages) == 404
    assert not called


def test_all_privileged_route_families_require_owner_session(monkeypatch):
    protected_paths = [
        "/api/v1/ops/request-budgets",
        "/api/v1/research/universe/scan",
        "/api/v1/research/universe/analyze",
        "/api/v1/research/binance-futures/BTCUSDT",
        "/api/v1/analysis/analyst/BTCUSDT",
        "/api/v1/coins/top-market-cap-10000/refresh",
        "/api/v1/scanner/auth/unknown",
    ]
    for path in protected_paths:
        messages, called = _invoke_middleware(monkeypatch, path, method="POST" if path.endswith("/refresh") or path.endswith("/analyze") or path.endswith("/scan") else "GET")
        assert _status(messages) == 401, path
        assert not called, path


def test_scanner_auth_session_endpoint_is_public_to_check_status(monkeypatch):
    messages, called = _invoke_middleware(monkeypatch, "/api/v1/scanner/auth/session")
    assert _status(messages) == 200
    assert called
