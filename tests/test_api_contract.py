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
    assert "/api/v1/private-memory/status" in paths
    assert "/api/v1/private-memory/entries" in paths
    assert "/api/v1/private-memory/search" in paths


def test_analysis_functions_are_documented_as_not_live_verified():
    operation = app.openapi()["paths"]["/api/v1/analysis/binance/{symbol}"]["get"]
    assert "Calculate deterministic indicators" in operation["description"]


def test_top_100_falls_back_to_coinlore_when_coinpaprika_is_unavailable(monkeypatch):
    def unavailable(*, limit):
        raise main.CoinPaprikaDataError("CoinPaprika unavailable")

    fallback_coins = [{
        "id": "90", "name": "Bitcoin", "symbol": "BTC",
        "market_cap_rank": 1, "price_usd": "50000",
    }]
    monkeypatch.setattr(main.coinpaprika_adapter, "get_top_market_cap", unavailable)
    monkeypatch.setattr(
        main.coinlore_adapter,
        "get_directory",
        lambda *, page, limit: {
            "source": "CoinLore API v2", "page": page, "limit": limit,
            "coins": fallback_coins, "total": 10000,
        },
    )

    result = main.get_top_market_cap_coins()

    assert result["fallback_for"] == "CoinPaprika Top 100"
    assert result["source"] == "CoinLore API v2"
    assert result["live_verified"] is False
    assert result["coins"][0]["name"] == "Bitcoin"
    assert result["coins"][0]["price_usd"] == "50000"


def test_top_100_returns_unavailable_only_if_both_sources_fail(monkeypatch):
    def unavailable(*, limit):
        raise main.CoinPaprikaDataError("CoinPaprika unavailable")

    def fallback_unavailable(*, page, limit):
        raise main.CoinLoreDataError("CoinLore unavailable")

    monkeypatch.setattr(main.coinpaprika_adapter, "get_top_market_cap", unavailable)
    monkeypatch.setattr(main.coinlore_adapter, "get_directory", fallback_unavailable)

    try:
        main.get_top_market_cap_coins()
    except main.HTTPException as exc:
        assert exc.status_code == 503
        assert exc.detail["source"] == "coinpaprika_and_coinlore"
    else:
        raise AssertionError("Expected an unavailable response when both providers fail")
