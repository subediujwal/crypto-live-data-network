from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_reports_application_ok_but_market_data_unverified():
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["market_data"]["status"] == "unverified"
    assert body["market_data"]["live_verified"] is False
    assert body["timestamp"]


def test_data_quality_does_not_claim_live_data():
    response = client.get("/api/v1/data-quality")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "unverified"
    assert body["live_verified"] is False
    assert body["sources_configured"] == 1
    assert body["sources"][0]["exchange"] == "binance"


def test_price_endpoint_returns_source_provenance(monkeypatch):
    from app import main

    monkeypatch.setattr(
        main.binance_adapter,
        "get_price",
        lambda symbol: {
            "exchange": "binance",
            "symbol": symbol,
            "price": "65000.00",
            "source": "Binance Spot public REST API",
            "source_timestamp": None,
            "data_status": "unverified",
            "live_verified": False,
        },
    )

    response = client.get("/api/v1/prices/BTCUSDT")

    assert response.status_code == 200
    body = response.json()
    assert body["exchange"] == "binance"
    assert body["symbol"] == "BTCUSDT"
    assert body["live_verified"] is False


def test_price_endpoint_rejects_invalid_symbol():
    response = client.get("/api/v1/prices/BTC%2FUSDT")

    assert response.status_code == 422
