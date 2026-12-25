import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import main


client = TestClient(main.app)


def _assert_policy_block(call, source="binance"):
    with pytest.raises(HTTPException) as caught:
        call()
    assert caught.value.status_code == 503
    assert caught.value.detail["source"] == source
    assert caught.value.detail["data_status"] == "unavailable"
    assert caught.value.detail["provider_access_enabled"] is False
    assert caught.value.detail["policy_gate"] == "provider_terms_review"
    assert caught.value.detail["terms_url"].endswith(".pdf")


def _fail_if_called(*args, **kwargs):
    raise AssertionError("Binance adapter must not be called while its policy gate is disabled.")


def test_direct_spot_and_futures_routes_block_before_upstream(monkeypatch):
    monkeypatch.setattr(main, "BINANCE_DATA_ACCESS_ENABLED", False)
    monkeypatch.setattr(main.binance_adapter, "get_price", _fail_if_called)
    monkeypatch.setattr(main.binance_adapter, "get_24h_stats", _fail_if_called)
    monkeypatch.setattr(main.binance_adapter, "get_recent_trade", _fail_if_called)
    monkeypatch.setattr(main.binance_adapter, "get_klines", _fail_if_called)
    monkeypatch.setattr(main.binance_futures_research_adapter, "get_research", _fail_if_called)

    _assert_policy_block(lambda: main.get_price("BTCUSDT"))
    _assert_policy_block(lambda: main.get_binance_24h_stats("BTCUSDT"))
    _assert_policy_block(lambda: main.get_binance_last_trade("BTCUSDT"))
    _assert_policy_block(lambda: main.get_candles("BTCUSDT", interval="1h", limit=100))
    _assert_policy_block(lambda: main.get_binance_futures_research("BTCUSDT", interval="1h", limit=100), "binance_futures")


def test_research_analysis_signal_and_assistant_paths_block_before_upstream(monkeypatch):
    monkeypatch.setattr(main, "BINANCE_DATA_ACCESS_ENABLED", False)
    monkeypatch.setattr(main.binance_adapter, "get_server_time_ms", _fail_if_called)
    monkeypatch.setattr(main.binance_adapter, "get_klines", _fail_if_called)
    monkeypatch.setattr(main.binance_adapter, "get_recent_trade", _fail_if_called)
    monkeypatch.setattr(main.bybit_adapter, "get_klines", _fail_if_called)

    _assert_policy_block(lambda: main.get_multi_timeframe_analysis("BTCUSDT", limit=100, require_server_time=True))
    _assert_policy_block(lambda: main.get_research_summary("BTCUSDT", interval="1h", limit=100))
    _assert_policy_block(lambda: main.get_public_market_signal("BTCUSDT"))
    _assert_policy_block(lambda: main.assistant_market_snapshot("BTCUSDT", interval="1h", limit=100))
    _assert_policy_block(lambda: main.get_binance_analysis("BTCUSDT", interval="1h", limit=100))


def test_private_analyst_path_blocks_before_submitting_provider_jobs(monkeypatch):
    monkeypatch.setattr(main, "BINANCE_DATA_ACCESS_ENABLED", False)
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setattr(main._ANALYST_FETCH_EXECUTOR, "submit", _fail_if_called)
    _assert_policy_block(lambda: main.get_five_timeframe_analyst_report("BTCUSDT"))


def test_http_routes_return_503_and_data_quality_reports_disabled_provider(monkeypatch):
    monkeypatch.setattr(main, "BINANCE_DATA_ACCESS_ENABLED", False)
    for path in (
        "/api/v1/prices/BTCUSDT",
        "/api/v1/stats/24h/binance/BTCUSDT",
        "/api/v1/last-trade/binance/BTCUSDT",
        "/api/v1/candles/BTCUSDT?interval=1h&limit=100",
        "/api/v1/research/summary/BTCUSDT?interval=1h&limit=100",
        "/api/v1/analysis/multi-timeframe/BTCUSDT?limit=100",
        "/api/v1/analysis/signal/BTCUSDT",
        "/api/v1/analysis/binance/BTCUSDT?interval=1h&limit=100",
        "/api/v1/research/binance-futures/BTCUSDT?interval=1h&limit=100",
        "/assistant/market/BTCUSDT?interval=1h&limit=100",
    ):
        response = client.get(path)
        assert response.status_code == 503, path
        body = response.json()["detail"]
        assert body["provider_access_enabled"] is False
        assert body["policy_gate"] == "provider_terms_review"

    quality = main.data_quality()
    binance = next(item for item in quality["sources"] if item.get("exchange") == "binance")
    futures = next(item for item in quality["sources"] if item.get("exchange") == "binance_futures")
    assert binance["status"] == futures["status"] == "unavailable"
    assert binance["access_enabled"] is futures["access_enabled"] is False
    assert binance["available_data"] == futures["available_data"] == []
