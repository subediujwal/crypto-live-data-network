from app import main
from app.main import app


def test_openapi_includes_market_and_analysis_routes():
    schema = app.openapi()
    paths = schema["paths"]
    assert "/api/v1/candles/{symbol}" in paths
    assert "/api/v1/candles/coinbase/{product_id}" in paths
    assert "/api/v1/analysis/binance/{symbol}" in paths
    assert "/api/v1/research/summary/{symbol}" in paths
    assert "/api/v1/analysis/analyst/{symbol}" in paths
    assert "/api/v1/analysis/multi-timeframe/{symbol}" in paths
    assert "/api/v1/analysis/signal/{symbol}" in paths
    assert "/api/v1/data-quality" in paths


def test_analysis_functions_are_documented_as_not_live_verified():
    operation = app.openapi()["paths"]["/api/v1/analysis/binance/{symbol}"]["get"]
    assert "Calculate deterministic indicators" in operation["description"]


def test_top_100_uses_coinlore_market_cap_ranked_first_page(monkeypatch):
    rows = [{
        "id": str(i), "name": f"Asset {i}", "symbol": f"A{i}",
        "market_cap_rank": i, "price_usd": 100-i, "market_cap_usd": 1000000-i,
        "source_timestamp": "2026-12-25T00:00:00+00:00",
        "received_at": "2026-12-25T00:00:01+00:00", "live_verified": False,
    } for i in range(1, 101)]
    result = {
        "source": "CoinLore API (aggregated market data)", "limit": 100,
        "snapshot_scope": "top_100_preview",
        "data_status": "aggregated_not_exchange_specific",
        "live_verified": False, "coins": rows,
    }
    calls = []
    monkeypatch.setattr(main.coinlore_adapter, "get_top_market_cap",
                        lambda **kwargs: (calls.append(kwargs), result)[1])
    response = main.get_top_market_cap_coins()
    assert calls == [{"limit": 100}]
    assert response["source"].startswith("CoinLore")
    assert response["live_verified"] is False
    assert len(response["coins"]) == 100
    assert [row["market_cap_rank"] for row in response["coins"]] == list(range(1, 101))


def test_top_100_returns_unavailable_when_coinlore_fails(monkeypatch):
    def unavailable(**kwargs):
        raise main.CoinLoreDataError("CoinLore unavailable", status_code=503, retry_after="5")
    monkeypatch.setattr(main.coinlore_adapter, "get_top_market_cap", unavailable)
    try:
        main.get_top_market_cap_coins()
    except main.HTTPException as exc:
        assert exc.status_code == 503
        assert exc.detail["source"] == "coinlore"
        assert exc.headers["Retry-After"] == "5"
    else:
        raise AssertionError("Expected an unavailable response when CoinLore is unavailable")
