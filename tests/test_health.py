from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_reports_application_ok_but_market_data_partially_configured():
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["market_data"]["status"] == "not_checked"
    assert body["market_data"]["live_verified"] is False
    assert body["timestamp"]



def test_readiness_returns_503_when_scan_store_is_not_initialized(monkeypatch):
    from app import main
    monkeypatch.setattr(main, "_scan_job_store", None)
    response = client.get("/api/v1/ready")
    assert response.status_code == 503
    assert response.json()["detail"] == {
        "status": "not_ready", "component": "scan_job_storage"
    }


def test_readiness_returns_ready_when_scan_store_is_reachable(monkeypatch):
    from app import main

    class ReadyStore:
        def check_ready(self):
            return True

    monkeypatch.setattr(main, "_scan_job_store", ReadyStore())
    response = client.get("/api/v1/ready")
    assert response.status_code == 200
    assert response.json()["status"] == "ready"
    assert response.json()["component"] == "scan_job_storage"


def test_readiness_hides_storage_connection_errors(monkeypatch):
    from app import main

    class BrokenStore:
        def check_ready(self):
            raise OSError("connection string contains private credentials")

    monkeypatch.setattr(main, "_scan_job_store", BrokenStore())
    response = client.get("/api/v1/ready")
    assert response.status_code == 503
    assert "credentials" not in response.text
    assert "connection string" not in response.text


def test_data_quality_does_not_claim_live_data():
    response = client.get("/api/v1/data-quality")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "configured_not_checked"
    assert body["live_verified"] is False
    assert body["sources_configured"] == 7
    assert body["sources"][0]["exchange"] == "binance"
    assert body["sources"][1]["exchange"] == "binance_futures"
    assert body["sources"][2]["exchange"] == "coinbase"
    assert body["sources"][3]["provider"] == "coinpaprika"
    assert body["sources"][4]["provider"] == "coinlore"
    assert body["sources"][5]["exchange"] == "bybit"
    assert "spot_ohlcv_klines" in body["sources"][5]["available_data"]
    assert body["sources"][6]["exchange"] == "kraken"
    assert "ohlcv_klines" in body["sources"][0]["available_data"]


def test_price_endpoint_returns_source_provenance(monkeypatch):
    from app import main
    monkeypatch.setattr(main.binance_adapter, "get_price", lambda symbol: {
        "exchange": "binance", "symbol": symbol, "price": "65000.00",
        "source": "Binance Spot public REST API", "source_timestamp": None,
        "data_status": "unverified", "live_verified": False,
    })
    response = client.get("/api/v1/prices/BTCUSDT")
    assert response.status_code == 200
    body = response.json()
    assert body["exchange"] == "binance"
    assert body["symbol"] == "BTCUSDT"
    assert body["live_verified"] is False


def test_price_endpoint_rejects_invalid_symbol():
    assert client.get("/api/v1/prices/BTC!USDT").status_code == 422


def test_candles_endpoint_returns_normalized_ohlcv(monkeypatch):
    from app import main
    monkeypatch.setattr(main.binance_adapter, "get_klines",
        lambda symbol, interval, limit: {
            "exchange": "binance", "symbol": symbol, "timeframe": interval,
            "live_verified": False, "candles": [{"open": "100", "close": "105"}],
        })
    response = client.get("/api/v1/candles/BTCUSDT?interval=5m&limit=25")
    assert response.status_code == 200
    body = response.json()
    assert body["exchange"] == "binance"
    assert body["timeframe"] == "5m"
    assert body["live_verified"] is False
    assert body["candles"][0]["close"] == "105"


def test_candles_endpoint_rejects_invalid_interval():
    assert client.get("/api/v1/candles/BTCUSDT?interval=2x").status_code == 422


def test_candles_endpoint_rejects_invalid_limit():
    assert client.get("/api/v1/candles/BTCUSDT?limit=501").status_code == 422



def test_readiness_reports_sqlite_storage_as_host_dependent_not_durable(monkeypatch):
    from app import main

    class ReadyStore:
        def check_ready(self):
            return True

    monkeypatch.setenv("SCAN_JOB_STORAGE", "sqlite")
    monkeypatch.setattr(main, "_scan_job_store", ReadyStore())
    response = client.get("/api/v1/ready")
    assert response.status_code == 200
    body = response.json()
    assert body["storage_backend"] == "sqlite"
    assert body["persistence"] == "local_filesystem"
    assert body["durability"] == "host_dependent"
    assert "Render Free" in body["durability_warning"]


def test_readiness_does_not_claim_external_database_durability_is_verified(monkeypatch):
    from app import main

    class ReadyStore:
        def check_ready(self):
            return True

    monkeypatch.setenv("SCAN_JOB_STORAGE", "postgres")
    monkeypatch.setattr(main, "_scan_job_store", ReadyStore())
    response = client.get("/api/v1/ready")
    assert response.status_code == 200
    body = response.json()
    assert body["persistence"] == "external_database"
    assert body["durability"] == "not_verified"
    assert "backup policy" in body["durability_warning"]


def test_data_quality_exposes_separate_provider_data_use_clearance(monkeypatch):
    response = client.get("/api/v1/data-quality")
    assert response.status_code == 200
    body = response.json()
    assert body["live_verified"] is False
    assert body["data_use_status"] == "not_cleared"
    assert "ChatGPT/third-party processing" in body["data_use_message"]
    by_provider = {
        item.get("provider") or item.get("exchange"): item
        for item in body["sources"]
    }
    assert by_provider["coinpaprika"]["data_use_status"] == "personal_use_only_no_redistribution"
    assert by_provider["coinlore"]["data_use_status"] == "clarification_required"
    assert by_provider["coinbase"]["data_use_status"] == "not_cleared"
    assert by_provider["kraken"]["data_use_status"] == "not_reviewed"
