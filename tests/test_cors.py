from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
LIVE_ORIGIN = "https://new-research-market-dashboard.onrender.com"


def test_live_static_site_origin_can_read_public_api_responses():
    response = client.get("/api/v1/health", headers={"Origin": LIVE_ORIGIN})

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == LIVE_ORIGIN
    assert "retry-after" in response.headers.get("access-control-expose-headers", "").lower()


def test_live_static_site_origin_passes_get_preflight():
    response = client.options(
        "/api/v1/coins?search=bitcoin",
        headers={
            "Origin": LIVE_ORIGIN,
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "accept",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == LIVE_ORIGIN
    assert "GET" in response.headers.get("access-control-allow-methods", "")


def test_unlisted_origin_is_not_granted_api_cors_access():
    response = client.get(
        "/api/v1/health",
        headers={"Origin": "https://untrusted.example"},
    )

    assert response.status_code == 200
    assert "access-control-allow-origin" not in response.headers
