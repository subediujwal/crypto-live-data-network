from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_reports_application_ok_but_market_data_unconfigured():
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["market_data"]["status"] == "not_configured"
    assert body["market_data"]["live_verified"] is False
    assert body["timestamp"]


def test_data_quality_does_not_claim_live_data():
    response = client.get("/api/v1/data-quality")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "not_configured"
    assert body["live_verified"] is False
    assert body["sources_configured"] == 0
