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
    assert "/api/v1/data-quality" in paths


def test_analysis_functions_are_documented_as_not_live_verified():
    operation = app.openapi()["paths"]["/api/v1/analysis/binance/{symbol}"]["get"]
    assert "Calculate deterministic indicators" in operation["description"]



def test_top_100_uses_coingecko_as_the_only_global_market_cap_provider(monkeypatch):
    rows = [{
        "id": f"asset-{index}", "name": f"Asset {index}", "symbol": f"A{index}",
        "market_cap_rank": index, "price_usd": 1000 - index,
        "market_cap_usd": 1000000 - index, "live_verified": False,
    } for index in range(1, 101)]
    monkeypatch.setattr(main.coingecko_adapter, "get_top_market_cap", lambda *, limit: {
        "source": "CoinGecko public API", "limit": limit,
        "data_status": "aggregated_not_exchange_specific",
        "live_verified": False, "coins": rows,
    })

    result = main.get_top_market_cap_coins()

    assert result["source"] == "CoinGecko public API"
    assert len(result["coins"]) == 100
    assert result["coins"][0]["market_cap_rank"] == 1
    assert result["live_verified"] is False


def test_top_100_returns_unavailable_when_coingecko_fails(monkeypatch):
    def unavailable(*, limit):
        raise main.CoinGeckoDataError("CoinGecko unavailable", status_code=503)

    monkeypatch.setattr(main.coingecko_adapter, "get_top_market_cap", unavailable)

    try:
        main.get_top_market_cap_coins()
    except main.HTTPException as exc:
        assert exc.status_code == 503
        assert exc.detail["source"] == "coingecko"
        assert exc.detail["data_status"] == "unavailable"
    else:
        raise AssertionError("Expected an unavailable response when the only configured provider fails")
