import asyncio
import base64

from fastapi.testclient import TestClient

from app.main import app
from app.security import AccessControlMiddleware


client = TestClient(app)
PASSWORD = "correct-horse-battery-staple-2026"


def _basic(username="owner", password=PASSWORD):
    token = base64.b64encode(f"{username}:{password}".encode("utf-8")).decode("ascii")
    return {"Authorization": f"Basic {token}"}


def test_public_mode_preserves_existing_unauthenticated_access(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    monkeypatch.delenv("APP_ACCESS_PASSWORD", raising=False)
    assert client.get("/").status_code == 200
    assert client.get("/api/v1/data-quality").status_code == 200


def test_private_mode_protects_dashboard_static_assets_and_api(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setenv("APP_ACCESS_PASSWORD", PASSWORD)
    monkeypatch.setenv("APP_ACCESS_USERNAME", "owner")

    for path in ("/", "/static/app.js", "/api/v1/data-quality"):
        response = client.get(path)
        assert response.status_code == 401
        assert response.headers["www-authenticate"].startswith("Basic ")
        assert response.headers["cache-control"] == "no-store"


def test_private_mode_allows_valid_basic_credentials(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setenv("APP_ACCESS_PASSWORD", PASSWORD)
    monkeypatch.setenv("APP_ACCESS_USERNAME", "owner")
    response = client.get("/api/v1/data-quality", headers=_basic())
    assert response.status_code == 200


def test_private_mode_rejects_wrong_username_or_password(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setenv("APP_ACCESS_PASSWORD", PASSWORD)
    monkeypatch.setenv("APP_ACCESS_USERNAME", "owner")
    assert client.get("/", headers=_basic(username="other")).status_code == 401
    assert client.get("/", headers=_basic(password="wrong-password")).status_code == 401


def test_private_mode_fails_closed_when_password_is_missing_or_weak(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setenv("APP_ACCESS_USERNAME", "owner")
    for password in ("", "short"):
        monkeypatch.setenv("APP_ACCESS_PASSWORD", password)
        assert client.get("/").status_code == 503


def test_private_mode_keeps_only_process_health_endpoint_open(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setenv("APP_ACCESS_PASSWORD", PASSWORD)
    assert client.get("/api/v1/health").status_code == 200
    assert client.get("/api/v1/health/").status_code in (401, 307, 404)


def test_unknown_access_mode_fails_closed(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "typo")
    assert client.get("/").status_code == 503


def test_malformed_authorization_header_is_rejected(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setenv("APP_ACCESS_PASSWORD", PASSWORD)
    response = client.get("/", headers={"Authorization": "Basic not-base64"})
    assert response.status_code == 401


def test_private_mode_does_not_exempt_non_get_health_methods(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setenv("APP_ACCESS_PASSWORD", PASSWORD)
    assert client.post("/api/v1/health").status_code == 401


def test_private_mode_fails_closed_for_basic_auth_username_with_colon(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setenv("APP_ACCESS_PASSWORD", PASSWORD)
    monkeypatch.setenv("APP_ACCESS_USERNAME", "invalid:username")
    assert client.get("/").status_code == 503



def _run_security_middleware(middleware, authorization=None, client_ip="198.51.100.10"):
    async def run():
        messages = []

        async def downstream(scope, receive, send):
            await send({"type": "http.response.start", "status": 204, "headers": []})
            await send({"type": "http.response.body", "body": b""})

        async def receive():
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(message):
            messages.append(message)

        middleware.app = downstream
        headers = []
        if authorization is not None:
            headers.append((b"authorization", authorization.encode("ascii")))
        scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "method": "GET",
            "path": "/private",
            "headers": headers,
            "client": (client_ip, 12345),
        }
        await middleware(scope, receive, send)
        response_start = next(message for message in messages if message["type"] == "http.response.start")
        return response_start["status"], dict(response_start["headers"])

    return asyncio.run(run())


def test_private_basic_auth_throttles_repeated_failures_per_peer(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setenv("APP_ACCESS_PASSWORD", PASSWORD)
    monkeypatch.setenv("APP_ACCESS_USERNAME", "owner")
    middleware = AccessControlMiddleware(lambda scope, receive, send: None)

    for _ in range(8):
        status, _headers = _run_security_middleware(
            middleware, authorization="Basic invalid", client_ip="198.51.100.20"
        )
        assert status == 401

    status, headers = _run_security_middleware(
        middleware, authorization="Basic invalid", client_ip="198.51.100.20"
    )
    assert status == 429
    assert int(headers[b"retry-after"]) >= 1

    # A different peer has an independent allowance.
    other_status, _ = _run_security_middleware(
        middleware, authorization="Basic invalid", client_ip="198.51.100.21"
    )
    assert other_status == 401


def test_successful_basic_auth_clears_peer_failure_counter(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setenv("APP_ACCESS_PASSWORD", PASSWORD)
    monkeypatch.setenv("APP_ACCESS_USERNAME", "owner")
    middleware = AccessControlMiddleware(lambda scope, receive, send: None)

    for _ in range(7):
        status, _headers = _run_security_middleware(
            middleware, authorization="Basic invalid", client_ip="198.51.100.30"
        )
        assert status == 401

    valid = _basic()["Authorization"]
    status, _headers = _run_security_middleware(
        middleware, authorization=valid, client_ip="198.51.100.30"
    )
    assert status == 204

    # The successful login resets the failure window for this peer.
    status, _headers = _run_security_middleware(
        middleware, authorization="Basic invalid", client_ip="198.51.100.30"
    )
    assert status == 401
