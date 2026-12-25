from fastapi.testclient import TestClient

from app import main


client = TestClient(main.app)


def test_futures_scalping_route_returns_explicit_hold_for_incomplete_snapshot(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    calls = []
    monkeypatch.setattr(
        main.binance_futures_research_adapter, "get_scalping_research",
        lambda symbol: calls.append(symbol) or {
            "timeframes": [], "recent_trade": None, "order_book": None, "mark_funding": None,
        },
    )
    response = client.get("/api/v1/analysis/futures-scalping/BTCUSDT")
    assert response.status_code == 200
    report = response.json()
    assert calls == ["BTCUSDT"]
    assert report["report_type"] == "binance_usdm_futures_scalping_research"
    assert report["signal"] == "HOLD"
    assert report["scenario"] is None
    assert report["execution_enabled"] is False
    assert report["is_trading_signal"] is False


def test_futures_scalping_route_rejects_non_usdt_pair_before_provider_fetch(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    calls = []
    monkeypatch.setattr(
        main.binance_futures_research_adapter, "get_scalping_research",
        lambda symbol: calls.append(symbol),
    )
    response = client.get("/api/v1/analysis/futures-scalping/BTCEUR")
    assert response.status_code == 422
    assert calls == []


def test_futures_scalping_route_maps_binance_region_restriction_without_fallback(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "public")

    def restricted(symbol):
        raise main.BinanceFuturesResearchError("region restricted", status_code=451)

    monkeypatch.setattr(main.binance_futures_research_adapter, "get_scalping_research", restricted)
    response = client.get("/api/v1/analysis/futures-scalping/BTCUSDT")
    assert response.status_code == 451
    assert response.json()["detail"]["upstream_status"] == 451


def test_futures_scalping_candidates_route_returns_liquidity_shortlist_not_signal(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    calls = []
    monkeypatch.setattr(
        main.binance_futures_research_adapter, "get_scalping_candidates",
        lambda limit: calls.append(limit) or {
            "research_type": "binance_usdm_futures_scalping_candidate_universe",
            "candidates": [{"symbol": "BTCUSDT", "quote_volume_24h": 100_000_000}],
        },
    )
    response = client.get("/api/v1/analysis/futures-scalping-candidates?limit=5")
    assert response.status_code == 200
    assert calls == [5]
    report = response.json()
    assert report["research_type"] == "binance_usdm_futures_scalping_candidate_universe"
    assert report["candidates"][0]["symbol"] == "BTCUSDT"
    assert "signal" not in report


def test_futures_scalping_candidates_route_validates_limit(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    calls = []
    monkeypatch.setattr(
        main.binance_futures_research_adapter, "get_scalping_candidates",
        lambda limit: calls.append(limit),
    )
    response = client.get("/api/v1/analysis/futures-scalping-candidates?limit=99")
    assert response.status_code == 422
    assert calls == []
