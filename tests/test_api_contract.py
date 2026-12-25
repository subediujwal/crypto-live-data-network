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
    assert "/api/v1/coins" in paths
    assert "/api/v1/coin-research/{coin_id}" in paths


def test_analysis_functions_are_documented_as_not_live_verified():
    operation = app.openapi()["paths"]["/api/v1/analysis/binance/{symbol}"]["get"]
    assert "Calculate deterministic indicators" in operation["description"]


def test_top_100_uses_attributed_coingecko_adapter(monkeypatch):
    result_payload = {
        "source": "CoinGecko public API",
        "attribution": "Data provided by CoinGecko",
        "limit": 100,
        "live_verified": False,
        "coins": [{"id": "bitcoin", "name": "Bitcoin", "symbol": "BTC", "price_usd": 50000}],
    }
    monkeypatch.setattr(main.coingecko_adapter, "get_top_market_cap", lambda *, limit: result_payload)
    result = main.get_top_market_cap_coins()
    assert result["source"] == "CoinGecko public API"
    assert result["attribution"] == "Data provided by CoinGecko"
    assert result["live_verified"] is False
    assert result["coins"][0]["id"] == "bitcoin"


def test_top_100_returns_rate_limit_with_retry_after(monkeypatch):
    def unavailable(*, limit):
        raise main.CoinGeckoDataError("CoinGecko rate limited", status_code=429, retry_after="60")

    monkeypatch.setattr(main.coingecko_adapter, "get_top_market_cap", unavailable)
    try:
        main.get_top_market_cap_coins()
    except main.HTTPException as exc:
        assert exc.status_code == 429
        assert exc.headers["Retry-After"] == "60"
        assert exc.detail["source"] == "coingecko"
    else:
        raise AssertionError("Expected a rate-limit response")


def test_top_100_returns_unavailable_when_coingecko_is_unavailable(monkeypatch):
    def unavailable(*, limit):
        raise main.CoinGeckoDataError("CoinGecko unavailable", status_code=503)

    monkeypatch.setattr(main.coingecko_adapter, "get_top_market_cap", unavailable)
    try:
        main.get_top_market_cap_coins()
    except main.HTTPException as exc:
        assert exc.status_code == 503
        assert exc.detail["source"] == "coingecko"
    else:
        raise AssertionError("Expected an unavailable response")
