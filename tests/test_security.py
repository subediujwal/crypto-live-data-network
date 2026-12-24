import base64

from fastapi.testclient import TestClient

from app.main import app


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
