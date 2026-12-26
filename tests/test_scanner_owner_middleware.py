import asyncio

from fastapi.testclient import TestClient

from app import main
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


def test_owner_auth_fails_closed_with_configuration_error_when_secret_is_missing(monkeypatch):
    monkeypatch.delenv("SCANNER_SESSION_SECRET", raising=False)
    messages, called = _invoke_middleware(monkeypatch, "/api/v1/scanner/latest", configure=False)
    assert _status(messages) == 503
    response_body = next(message["body"] for message in messages if message["type"] == "http.response.body")
    assert b"scanner_owner_auth_not_configured" in response_body
    assert not called

def test_analyst_owner_route_reports_missing_auth_configuration(monkeypatch):
    monkeypatch.delenv("SCANNER_SESSION_SECRET", raising=False)
    monkeypatch.delenv("SCANNER_OWNER_PASSWORD", raising=False)
    messages, called = _invoke_middleware(
        monkeypatch, "/api/v1/analysis/analyst/BTCUSDT", configure=False,
    )
    assert _status(messages) == 503
    response_body = next(message["body"] for message in messages if message["type"] == "http.response.body")
    assert b"scanner_owner_auth_not_configured" in response_body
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


def test_login_session_cookie_and_logout_lifecycle(monkeypatch):
    with main._SCANNER_LOGIN_LOCK:
        main._SCANNER_LOGIN_ATTEMPTS.clear()
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    monkeypatch.setenv("SCANNER_SESSION_SECRET", SESSION_SECRET)
    monkeypatch.setenv("SCANNER_OWNER_PASSWORD", OWNER_PASSWORD)
    with TestClient(main.app, base_url="https://testserver") as client:
        headers = {
            "Origin": "https://testserver",
            "X-Requested-With": "XMLHttpRequest",
        }
        login = client.post(
            "/api/v1/scanner/auth/login",
            json={"password": OWNER_PASSWORD},
            headers=headers,
        )
        assert login.status_code == 200
        cookie_header = login.headers.get("set-cookie", "").lower()
        assert "httponly" in cookie_header
        assert "secure" in cookie_header
        assert "samesite=strict" in cookie_header
        assert "path=/api/v1/" in cookie_header
        session = client.get("/api/v1/scanner/auth/session")
        assert session.status_code == 200
        assert session.json()["authenticated"] is True

        logout = client.post("/api/v1/scanner/auth/logout", headers=headers)
        assert logout.status_code == 200
        session_after_logout = client.get("/api/v1/scanner/auth/session")
        assert session_after_logout.status_code == 200
        assert session_after_logout.json()["authenticated"] is False


def test_signed_session_reaches_owner_guarded_fastapi_route(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    monkeypatch.setenv("SCANNER_SESSION_SECRET", SESSION_SECRET)
    monkeypatch.setenv("SCANNER_OWNER_PASSWORD", OWNER_PASSWORD)
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_SCAN_ENABLED", True)
    monkeypatch.setattr(main, "BINANCE_USDM_FUTURES_DATA_USE_CLEARED", False)
    token = create_scanner_session(secret=SESSION_SECRET)
    with TestClient(main.app, base_url="https://testserver") as client:
        denied = client.get("/api/v1/research/binance-futures/BTCUSDT")
        assert denied.status_code == 401
        owner = client.get(
            "/api/v1/research/binance-futures/BTCUSDT",
            headers={"Cookie": f"cldn_scanner_session={token}"},
        )
        # The owner gate passes, then the independent provider-clearance gate denies.
        assert owner.status_code == 503
        assert owner.json()["detail"]["status"] == "provider_access_disabled"
        assert owner.json()["detail"]["upstream_request_performed"] is False

def test_scanner_session_endpoint_reports_missing_or_weak_owner_configuration(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    monkeypatch.delenv("SCANNER_OWNER_PASSWORD", raising=False)
    monkeypatch.delenv("SCANNER_SESSION_SECRET", raising=False)

    with TestClient(main.app, base_url="https://testserver") as client:
        missing = client.get("/api/v1/scanner/auth/session")
        assert missing.status_code == 503
        assert missing.json()["detail"]["error"] == "scanner_owner_auth_not_configured"
        assert missing.headers["cache-control"] == "no-store"

        monkeypatch.setenv("SCANNER_OWNER_PASSWORD", "short")
        monkeypatch.setenv("SCANNER_SESSION_SECRET", SESSION_SECRET)
        weak = client.get("/api/v1/scanner/auth/session")
        assert weak.status_code == 503
        assert weak.json()["detail"]["error"] == "scanner_owner_auth_not_configured"

def test_login_rejects_cross_origin_and_rate_limits_failed_passwords(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    monkeypatch.setenv("SCANNER_SESSION_SECRET", SESSION_SECRET)
    monkeypatch.setenv("SCANNER_OWNER_PASSWORD", OWNER_PASSWORD)
    with main._SCANNER_LOGIN_LOCK:
        main._SCANNER_LOGIN_ATTEMPTS.clear()

    with TestClient(main.app, base_url="https://testserver") as client:
        headers = {"Origin": "https://testserver", "X-Requested-With": "XMLHttpRequest"}
        cross_origin = client.post(
            "/api/v1/scanner/auth/login",
            json={"password": OWNER_PASSWORD},
            headers={**headers, "Origin": "https://attacker.example"},
        )
        assert cross_origin.status_code == 403

        for _ in range(5):
            failed = client.post(
                "/api/v1/scanner/auth/login",
                json={"password": "incorrect-owner-password"},
                headers=headers,
            )
            assert failed.status_code == 401

        limited = client.post(
            "/api/v1/scanner/auth/login",
            json={"password": "incorrect-owner-password"},
            headers=headers,
        )
        assert limited.status_code == 429
        assert int(limited.headers["Retry-After"]) > 0


def test_every_privileged_route_matrix_entry_denies_anonymous_requests(monkeypatch):
    """Keep the documented owner-only route matrix executable at middleware level."""
    protected_requests = [
        ("/api/v1/research/hourly/latest", "GET", b"force=true"),
        ("/api/v1/research/binance-futures/BTCUSDT", "GET", b""),
        ("/api/v1/analysis/analyst/BTCUSDT", "GET", b""),
        ("/api/v1/ops/request-budgets", "GET", b""),
        ("/api/v1/research/universe/scan", "POST", b""),
        ("/api/v1/research/universe/analyze", "POST", b""),
        ("/api/v1/coins/top-market-cap-10000/refresh", "POST", b""),
        ("/api/v1/scanner/cooldown", "GET", b""),
        ("/api/v1/scanner/scan", "POST", b""),
        ("/api/v1/scanner/futures/scan", "POST", b""),
        ("/api/v1/scanner/latest", "GET", b""),
        ("/api/v1/scanner/scans/scan-123", "GET", b""),
        ("/api/v1/scanner/backtest/BTCUSDT", "GET", b""),
        ("/api/v1/scanner/scans/scan-123/result", "GET", b""),
        ("/api/v1/scanner/scans/scan-123/backtest/BTCUSDT", "POST", b""),
    ]

    for path, method, query in protected_requests:
        messages, called = _invoke_middleware(
            monkeypatch, path, method=method, query=query
        )
        assert _status(messages) == 401, f"{method} {path}"
        assert not called, f"anonymous request reached {method} {path}"


def test_concurrent_owner_login_attempts_are_reserved_atomically(monkeypatch):
    from concurrent.futures import ThreadPoolExecutor

    with main._SCANNER_LOGIN_LOCK:
        main._SCANNER_LOGIN_ATTEMPTS.clear()

    monkeypatch.setattr(main, "verify_scanner_owner_password", lambda _password: False)

    def verify(_):
        return main._verify_scanner_login("concurrent-client", "wrong-password")

    with ThreadPoolExecutor(max_workers=24) as pool:
        results = list(pool.map(verify, range(24)))

    assert sum(not authenticated and retry_after == 0 for authenticated, retry_after in results) == 5
    assert sum(not authenticated and retry_after > 0 for authenticated, retry_after in results) == 19
    with main._SCANNER_LOGIN_LOCK:
        assert len(main._SCANNER_LOGIN_ATTEMPTS["concurrent-client"]) == 5
        main._SCANNER_LOGIN_ATTEMPTS.clear()


def test_six_successful_owner_logins_do_not_trigger_failed_login_throttle(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    monkeypatch.setenv("SCANNER_SESSION_SECRET", SESSION_SECRET)
    monkeypatch.setenv("SCANNER_OWNER_PASSWORD", OWNER_PASSWORD)
    with main._SCANNER_LOGIN_LOCK:
        main._SCANNER_LOGIN_ATTEMPTS.clear()

    with TestClient(main.app, base_url="https://testserver") as client:
        headers = {"Origin": "https://testserver", "X-Requested-With": "XMLHttpRequest"}
        for _ in range(6):
            response = client.post(
                "/api/v1/scanner/auth/login",
                json={"password": OWNER_PASSWORD},
                headers=headers,
            )
            assert response.status_code == 200

    with main._SCANNER_LOGIN_LOCK:
        assert not main._SCANNER_LOGIN_ATTEMPTS


def test_owner_session_cookie_is_not_secure_only_in_explicit_local_development(monkeypatch):
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    monkeypatch.setenv("SCANNER_SESSION_SECRET", SESSION_SECRET)
    monkeypatch.setenv("SCANNER_OWNER_PASSWORD", OWNER_PASSWORD)
    with TestClient(main.app, base_url="http://testserver") as client:
        response = client.post(
            "/api/v1/scanner/auth/login",
            json={"password": OWNER_PASSWORD},
            headers={
                "Origin": "http://testserver",
                "X-Requested-With": "XMLHttpRequest",
            },
        )
    assert response.status_code == 200
    cookie_header = response.headers.get("set-cookie", "").lower()
    assert "httponly" in cookie_header
    assert "samesite=strict" in cookie_header
    assert "secure" not in cookie_header


def test_login_throttle_ignores_untrusted_forwarded_for_headers(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    monkeypatch.setenv("SCANNER_SESSION_SECRET", SESSION_SECRET)
    monkeypatch.setenv("SCANNER_OWNER_PASSWORD", OWNER_PASSWORD)
    with main._SCANNER_LOGIN_LOCK:
        main._SCANNER_LOGIN_ATTEMPTS.clear()

    with TestClient(main.app, base_url="https://testserver") as client:
        base_headers = {
            "Origin": "https://testserver",
            "X-Requested-With": "XMLHttpRequest",
        }
        for index in range(5):
            response = client.post(
                "/api/v1/scanner/auth/login",
                json={"password": "incorrect-owner-password"},
                headers={**base_headers, "X-Forwarded-For": f"198.51.100.{index + 1}"},
            )
            assert response.status_code == 401
        limited = client.post(
            "/api/v1/scanner/auth/login",
            json={"password": "incorrect-owner-password"},
            headers={**base_headers, "X-Forwarded-For": "203.0.113.99"},
        )
        assert limited.status_code == 429
