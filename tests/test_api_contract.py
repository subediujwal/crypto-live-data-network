from app.main import app


def test_openapi_includes_market_and_analysis_routes():
    schema = app.openapi()
    paths = schema["paths"]
    assert "/api/v1/candles/{symbol}" in paths
    assert "/api/v1/candles/coinbase/{product_id}" in paths
    assert "/api/v1/analysis/binance/{symbol}" in paths
    assert "/api/v1/research/summary/{symbol}" in paths
    assert "/api/v1/analysis/multi-timeframe/{symbol}" in paths
    assert "/api/v1/data-quality" in paths


def test_analysis_functions_are_documented_as_not_live_verified():
    operation = app.openapi()["paths"]["/api/v1/analysis/binance/{symbol}"]["get"]
    assert "Calculate deterministic indicators" in operation["description"]
