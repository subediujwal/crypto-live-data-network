from fastapi.testclient import TestClient
import pytest
from app.main import app

client = TestClient(app)


def test_dashboard_and_static_assets_are_served():
    page = client.get("/")
    assert page.status_code == 200
    assert "Crypto Live Data Network" in page.text
    assert "Search all listed coins" in page.text
    assert 'id="global-coin-rows"' in page.text
    assert "<th>MARKET CAP</th>" in page.text
    assert "<th>24H VOLUME</th>" in page.text
    assert 'id="global-market-cap"' in page.text
    assert 'id="btc-dominance"' in page.text
    assert 'id="eth-dominance"' in page.text
    assert 'id="fear-greed"' in page.text
    assert 'id="market-rankings"' in page.text
    assert 'id="top-gainers"' in page.text
    assert 'id="top-losers"' in page.text
    assert 'id="top-volume"' in page.text
    assert 'id="ai-analyst"' in page.text
    assert 'id="run-analyst"' in page.text
    assert 'id="analyst-json-link"' in page.text
    assert 'id="signal-archive"' in page.text
    assert 'id="refresh-signals"' in page.text
    assert 'id="signal-archive-table"' in page.text
    assert 'id="futures-analytics"' in page.text
    assert 'id="stablecoin-monitor"' in page.text
    assert 'id="load-stablecoins"' in page.text
    assert 'id="market-scanners"' in page.text
    assert 'id="load-volatility"' in page.text
    assert 'id="load-breakouts"' in page.text
    assert 'id="load-futures"' in page.text
    css = client.get("/static/styles.css")
    assert css.status_code == 200
    assert ".directory-tools" in css.text
    script = client.get("/static/app.js")
    assert script.status_code == 200
    assert "loadGlobalMarket" in script.text
    assert "loadMarketRankings" in script.text
    assert "loadAnalyst" in script.text
    assert "let analystRequestId=0;" in script.text
    assert "if(requestId!==analystRequestId)return;" in script.text
    assert 'loadSignalArchive();loadChart();loadAnalysis();loadAnalyst();' in script.text
    assert 'BUY RESEARCH' in script.text and 'SELL RESEARCH' in script.text
    assert 'HOLD · NO QUALIFIED SIGNAL' in script.text
    assert 'No verified recent-trade reference' in script.text
    assert "loadSignalArchive" in script.text
    assert "loadFutures" in script.text
    assert "loadStablecoinMonitor" in script.text
    assert "/api/v1/stablecoins/monitor" in script.text
    assert "loadVolatilityScanner" in script.text
    assert "loadBreakoutScanner" in script.text
    assert "/api/v1/scanners/volatility" in script.text
    assert "/api/v1/futures/" in script.text
    assert "/api/v1/signals/history" in script.text
    assert "/api/v1/analyst/" in script.text
    assert "renderMarketRanking" in script.text
    assert "coin-logo-fallback" in script.text
    assert "API cache" in script.text
    assert "catalogue_cache_age_seconds" in script.text
    assert 'empty.textContent="Loading "+venueLabel+" candlestick data' in script.text
    assert 'id="chart-exchange"' in page.text
    assert 'id="chart-source-note"' in page.text
    assert "canvas.getBoundingClientRect()" in script.text
    assert "maxVolume" in script.text
    assert 'chartCanvas.addEventListener("pointermove"' in script.text
    assert 'chartCanvas.addEventListener("pointerleave"' in script.text
    assert 'chartCanvas.addEventListener("wheel"' in script.text
    assert 'chartCanvas.addEventListener("pointerdown"' in script.text
    assert 'chartCanvas.addEventListener("pointerup"' in script.text
    assert 'id="chart-older"' in page.text
    assert 'id="chart-latest"' in page.text
    assert "end_time_ms" in script.text
    assert "searchQuickCoins" in script.text
    assert "/api/v1/coins?" in script.text
    assert "selectedCoinName" in script.text
    assert "chartRequestId" in script.text
    assert "analysisRequestId" in script.text
    assert "if(requestId!==analysisRequestId)return;" in script.text
    assert "if(requestId!==chartRequestId)return;" in script.text
    assert "setTimeout(loadChart,180)" in script.text
    assert 'href="#chart">Charts</a>' in page.text
    assert page.text.index('id="chart"') < page.text.index('id="overview"')
    for timeframe in ("15m", "1h", "4h", "6h", "1d"):
        assert f">{timeframe}</option>" in page.text
    assert 'id="quick-search"' in page.text
    assert page.text.index('id="quick-search"') < page.text.index('id="chart"')
    assert page.text.index('id="quick-search"') < page.text.index('id="quick-analysis"') < page.text.index('id="chart"')
    assert 'id="quick-analysis-direction"' in page.text
    assert 'id="quick-analysis-confidence"' in page.text
    assert 'id="quick-analysis-quality"' in page.text
    assert 'id="selected-coin-name"' in page.text
    assert 'id="price-chart"' in page.text


def test_data_quality_reports_two_exchange_sources_and_global_catalogue():
    response = client.get("/api/v1/data-quality")
    assert response.status_code == 200
    body = response.json()
    assert body["sources_configured"] == 5
    assert {item["exchange"] for item in body["sources"] if "exchange" in item} == {"binance", "coinbase", "bybit", "kraken"}
    assert any(item.get("provider") == "coingecko" for item in body["sources"])
    assert body["live_verified"] is False


def test_global_coin_directory_route_returns_paginated_asset_catalogue(monkeypatch):
    from app import main
    monkeypatch.setattr(main.coingecko_adapter, "get_directory", lambda **kwargs: {
        "schema_version": "1.0", "catalogue_count": 12345, "total": 1,
        "page": kwargs["page"], "limit": kwargs["limit"], "pages": 1,
        "source": "CoinGecko Demo API", "live_verified": False,
        "coins": [{"id": "bitcoin", "name": "Bitcoin", "symbol": "BTC",
                   "price_usd": 67000, "change_24h_pct": 1.0,
                   "data_status": "aggregated_price", "live_verified": False}],
    })
    response = client.get("/api/v1/coins?search=btc&page=1&limit=50")
    assert response.status_code == 200
    body = response.json()
    assert body["catalogue_count"] == 12345
    assert body["coins"][0]["id"] == "bitcoin"
    assert body["live_verified"] is False


def test_global_coin_directory_validates_pagination():
    response = client.get("/api/v1/coins?page=0")
    assert response.status_code == 422


def test_coinbase_candle_endpoint_preserves_venue(monkeypatch):
    from app import main
    monkeypatch.setattr(main.coinbase_adapter, "get_candles", lambda product, granularity, start, end: {
        "exchange":"coinbase", "symbol":product, "timeframe":granularity,
        "live_verified":False, "candles":[]
    })
    response = client.get("/api/v1/candles/coinbase/BTC-USD?granularity=ONE_MINUTE&start=100&end=160")
    assert response.status_code == 200
    assert response.json()["exchange"] == "coinbase"


def test_coinbase_candle_endpoint_rejects_bad_granularity():
    response = client.get("/api/v1/candles/coinbase/BTC-USD?granularity=INVALID")
    assert response.status_code == 422


def test_analysis_endpoint_returns_source_aware_indicators(monkeypatch):
    from app import main
    candles=[]
    for i in range(60):
        close=100+i
        candles.append({"open":str(close-0.5),"high":str(close+1),"low":str(close-1),
                        "close":str(close),"volume":"10","open_time":str(i),"close_time":str(i+1)})
    monkeypatch.setattr(main.binance_adapter, "get_klines", lambda symbol, interval, limit: {
        "exchange":"binance","symbol":symbol,"timeframe":interval,
        "source":"test","source_url":"https://example.invalid","received_at":"2026-01-01T00:00:00+00:00",
        "data_status":"timestamped_candles","live_verified":False,"candles":candles[:limit]
    })
    response=client.get("/api/v1/analysis/binance/BTCUSDT?interval=1h&limit=60")
    assert response.status_code == 200
    body=response.json()
    assert body["exchange"] == "binance"
    assert body["live_verified"] is False
    assert body["analysis"]["rsi_14"] == 100
    assert body["analysis"]["trend"] == "bullish"

def test_recent_trade_routes_keep_exchange_identity(monkeypatch):
    from app import main
    monkeypatch.setattr(main.binance_adapter, "get_recent_trade", lambda symbol, age: {
        "exchange":"binance","symbol":symbol,"live_verified":True,"data_status":"verified_recent_trade"
    })
    monkeypatch.setattr(main.coinbase_adapter, "get_recent_trade", lambda product, age: {
        "exchange":"coinbase","symbol":product,"live_verified":True,"data_status":"verified_recent_trade"
    })
    assert client.get("/api/v1/last-trade/binance/BTCUSDT").json()["exchange"] == "binance"
    assert client.get("/api/v1/last-trade/coinbase/BTC-USD").json()["exchange"] == "coinbase"

def test_ai_research_summary_contains_reproducible_provenance(monkeypatch):
    from app import main
    candles=[]
    for i in range(60):
        close=100+i
        candles.append({"open":str(close-0.5),"high":str(close+1),"low":str(close-1),
                        "close":str(close),"volume":"10","open_time":str(i),"close_time":str(i+1)})
    monkeypatch.setattr(main.binance_adapter, "get_recent_trade", lambda symbol: {
        "exchange":"binance","symbol":symbol,"price":"159","live_verified":True,
        "data_status":"verified_recent_trade","source_timestamp":"2026-01-01T00:00:00+00:00",
        "received_at":"2026-01-01T00:00:01+00:00","freshness":{"age_ms":1000}
    })
    monkeypatch.setattr(main.binance_adapter, "get_klines", lambda symbol, interval, limit: {
        "exchange":"binance","symbol":symbol,"timeframe":interval,"source":"test",
        "source_url":"https://example.invalid","received_at":"2026-01-01T00:00:01+00:00",
        "timestamp_semantics":"test candle boundary","data_status":"timestamped_candles",
        "live_verified":False,"candles":candles[:limit]
    })
    response=client.get("/api/v1/research/summary/BTCUSDT?interval=1h&limit=60")
    assert response.status_code == 200
    body=response.json()
    assert body["schema_version"] == "1.0"
    assert body["market_observation"]["live_verified"] is True
    assert body["candle_window"]["live_verified"] is False
    assert body["technical_analysis"]["trend"] == "bullish"

def test_ai_research_summary_keeps_candle_analysis_when_trade_feed_is_limited(monkeypatch):
    from app import main
    from app.exchanges.binance import ExchangeDataError
    candles=[]
    for i in range(60):
        close=100+i
        candles.append({"open":str(close-0.5),"high":str(close+1),"low":str(close-1),
                        "close":str(close),"volume":"10","open_time":str(i),"close_time":str(i+1)})
    def limited(symbol):
        raise ExchangeDataError("rate limited", status_code=429, retry_after="5")
    monkeypatch.setattr(main.binance_adapter, "get_recent_trade", limited)
    monkeypatch.setattr(main.binance_adapter, "get_klines", lambda symbol, interval, limit: {
        "exchange":"binance","symbol":symbol,"timeframe":interval,"source":"test",
        "source_url":"https://example.invalid","received_at":"2026-01-01T00:00:01+00:00",
        "timestamp_semantics":"test candle boundary","data_status":"timestamped_candles",
        "live_verified":False,"candles":candles[:limit]
    })
    response=client.get("/api/v1/research/summary/BTCUSDT?interval=1h&limit=60")
    assert response.status_code == 200
    body=response.json()
    assert body["market_observation"] is None
    assert body["data_quality"]["recent_trade_live_verified"] is False
    assert body["data_quality"]["recent_trade_error"]["upstream_status"] == 429
    assert body["technical_analysis"]["sample_size"] == 60


@pytest.mark.parametrize(("upstream_status", "expected_status"), [(429, 503), (451, 502), (503, 502)])
def test_coinbase_trade_provider_failures_are_explicit_and_rate_limits_keep_retry_after(monkeypatch, upstream_status, expected_status):
    from app import main
    from app.exchanges.binance import ExchangeDataError
    def unavailable(product, max_age):
        raise ExchangeDataError("Coinbase provider unavailable", status_code=upstream_status,
                                retry_after="9" if upstream_status == 429 else None)
    monkeypatch.setattr(main.coinbase_adapter, "get_recent_trade", unavailable)
    response = client.get("/api/v1/last-trade/coinbase/BTC-USD?max_age_seconds=30")
    assert response.status_code == expected_status
    detail = response.json()["detail"]
    assert detail["source"] == "coinbase"
    assert detail["upstream_status"] == upstream_status
    assert detail["data_status"] == "unavailable"
    if upstream_status == 429:
        assert response.headers["retry-after"] == "9"
        assert detail["retry_policy"].startswith("Honor the source Retry-After")


def test_coinbase_trade_timeout_is_reported_as_upstream_unavailable(monkeypatch):
    from app import main
    from app.exchanges.binance import ExchangeDataError
    monkeypatch.setattr(main.coinbase_adapter, "get_recent_trade",
                        lambda *args: (_ for _ in ()).throw(ExchangeDataError("Coinbase request timed out.")))
    response = client.get("/api/v1/last-trade/coinbase/ETH-USD")
    assert response.status_code == 502
    assert response.json()["detail"]["data_status"] == "unavailable"
    assert "timed out" in response.json()["detail"]["error"]

def test_multi_timeframe_analysis_keeps_each_timeframe_separate(monkeypatch):
    from app import main
    candles=[]
    for i in range(60):
        close=100+i
        candles.append({"open":str(close-0.5),"high":str(close+1),"low":str(close-1),
                        "close":str(close),"volume":"10","open_time":str(i),"close_time":str(i+1)})
    monkeypatch.setattr(main.binance_adapter, "get_klines", lambda symbol, interval, limit: {
        "exchange":"binance","symbol":symbol,"timeframe":interval,"source":"test",
        "source_url":"https://example.invalid","received_at":"2026-01-01T00:00:01+00:00",
        "data_status":"timestamped_candles","live_verified":False,"candles":candles[:limit]
    })
    response=client.get("/api/v1/analysis/multi-timeframe/BTCUSDT?limit=60")
    assert response.status_code == 200
    body=response.json()
    assert [item["timeframe"] for item in body["timeframes"]] == ["15m","1h","4h","6h","1d"]
    assert all(item["analysis_candle_count"] == item["analysis"]["sample_size"] for item in body["timeframes"])
    assert all(item["live_verified"] is False for item in body["timeframes"])
    assert all("analysis" in item for item in body["timeframes"])

def test_shareable_coin_page_accepts_valid_binance_pair():
    response=client.get("/coin/BTCUSDT")
    assert response.status_code == 200
    assert "Bitcoin" in response.text
    assert "Search a coin to analyze" in response.text
    assert 'id="chart-symbol"' in response.text
    assert 'id="coin-page-link"' in response.text
    assert "Search all listed coins" in response.text


def test_shareable_coin_page_rejects_invalid_pair():
    response=client.get("/coin/BTC-USD")
    assert response.status_code == 404

def test_24h_stats_route_preserves_unverified_rolling_window_status(monkeypatch):
    from app import main
    monkeypatch.setattr(main.binance_adapter, "get_24h_stats", lambda symbol: {
        "exchange":"binance","symbol":symbol,"price_change_percent":"1.2",
        "quote_volume":"1000000","data_status":"rolling_24h_statistics_unverified",
        "live_verified":False
    })
    response=client.get("/api/v1/stats/24h/binance/BTCUSDT")
    assert response.status_code == 200
    assert response.json()["live_verified"] is False
    assert response.json()["quote_volume"] == "1000000"


def test_data_quality_does_not_claim_exchange_connectivity_without_probes():
    response = client.get("/api/v1/data-quality")
    body = response.json()
    assert body["status"] == "configured_not_checked"
    assert all(source["status"] == "configured_not_checked" for source in body["sources"])


def _scanner_candles(direction="bullish"):
    candles=[]
    for index in range(60):
        close=100+index*0.05+index*index*0.002 if direction=="bullish" else 110-index*0.05-index*index*0.002
        candles.append({"open":str(close-0.02),"high":str(close+0.05),"low":str(close-0.05),
                        "close":str(close),"volume":"100","is_closed":True})
    candles[-1]["volume"]="300"
    return candles


def test_volatility_scanner_api_returns_ranked_completed_candle_metrics_and_caches(monkeypatch):
    from app import main
    symbols=["BTCUSDT","ETHUSDT"]
    monkeypatch.setattr(main.binance_adapter,"get_top_usdt_symbols",
                        lambda limit:{"symbols":symbols,"source":"test","universe_count":2})
    calls=[]
    monkeypatch.setattr(main.binance_adapter,"get_klines",lambda symbol,timeframe,limit:(
        calls.append((symbol,timeframe,limit)) or {
            "exchange":"binance","source":"Binance Spot","source_url":"test",
            "received_at":"2026-12-24T12:00:00+00:00","data_status":"historical_ohlcv",
            "candles":_scanner_candles("bullish"),
        }
    ))
    first=client.get("/api/v1/scanners/volatility?timeframe=1h&limit=5")
    second=client.get("/api/v1/scanners/volatility?timeframe=1h&limit=5")
    assert first.status_code == 200
    assert first.json()["data_quality"]["status"] == "complete"
    assert first.json()["results"][0]["atr_pct"] > 0
    assert second.json()["cache_status"] == "cached"
    assert len(calls) == 2


def test_breakout_scanner_api_orders_confirmed_setups_and_preserves_source(monkeypatch):
    from app import main
    monkeypatch.setattr(main.binance_adapter,"get_top_usdt_symbols",
                        lambda limit:{"symbols":["BTCUSDT","ETHUSDT"],"source":"test"})
    def fake_klines(symbol,timeframe,limit):
        return {
            "exchange":"binance","source":"Binance Spot","source_url":"test",
            "received_at":"2026-12-24T12:00:00+00:00","data_status":"historical_ohlcv",
            "candles":_scanner_candles("bullish" if symbol=="BTCUSDT" else "bearish"),
        }
    monkeypatch.setattr(main.binance_adapter,"get_klines",fake_klines)
    response=client.get("/api/v1/scanners/breakouts?timeframe=4h&limit=7")
    assert response.status_code == 200
    results=response.json()["results"]
    assert results[0]["status"] == "confirmed_bullish_breakout"
    assert results[0]["exchange"] == "binance"
    assert results[1]["status"] == "confirmed_bearish_breakout"
    assert response.json()["is_trading_signal"] is False


def test_stablecoin_monitor_api_exposes_relative_usdt_deviation(monkeypatch):
    from app import main
    payload={"exchange":"binance","quote_currency":"USDT","reference_price":1.0,
             "reference_semantics":"relative to USDT only","global_supply_included":False,
             "records":[{"symbol":"USDCUSDT","peg_deviation_bps_vs_usdt":-10.0,"live_verified":True}]}
    monkeypatch.setattr(main.binance_adapter,"get_stablecoin_monitor",lambda:payload)
    response=client.get("/api/v1/stablecoins/monitor")
    assert response.status_code == 200
    assert response.json()["global_supply_included"] is False
    assert response.json()["records"][0]["peg_deviation_bps_vs_usdt"] == -10.0


def test_stablecoin_monitor_api_returns_upstream_unavailable(monkeypatch):
    from app import main
    from app.exchanges.binance import ExchangeDataError
    monkeypatch.setattr(main.binance_adapter,"get_stablecoin_monitor",
                        lambda: (_ for _ in ()).throw(ExchangeDataError("rate limited",status_code=429)))
    response=client.get("/api/v1/stablecoins/monitor")
    assert response.status_code == 503
    assert response.json()["detail"]["upstream_status"] == 429
    assert response.json()["detail"]["data_status"] == "unavailable"


def test_market_scanner_api_returns_partial_results_on_symbol_failure(monkeypatch):
    from app import main
    from app.exchanges.binance import ExchangeDataError
    monkeypatch.setattr(main.binance_adapter,"get_top_usdt_symbols",
                        lambda limit:{"symbols":["BTCUSDT","ETHUSDT"],"source":"test"})
    def fake_klines(symbol,timeframe,limit):
        if symbol=="ETHUSDT":
            raise ExchangeDataError("rate limited")
        return {
            "exchange":"binance","source":"Binance Spot","source_url":"test",
            "received_at":"2026-12-24T12:00:00+00:00","data_status":"historical_ohlcv",
            "candles":_scanner_candles(),
        }
    monkeypatch.setattr(main.binance_adapter,"get_klines",fake_klines)
    response=client.get("/api/v1/scanners/volatility?timeframe=1d&limit=6")
    assert response.status_code == 200
    assert response.json()["data_quality"]["status"] == "partial"
    assert response.json()["data_quality"]["failed_symbols"] == 1
    assert response.json()["errors"][0]["symbol"] == "ETHUSDT"


def test_market_scanner_rejects_unsupported_timeframe():
    response=client.get("/api/v1/scanners/volatility?timeframe=5m&limit=10")
    assert response.status_code == 422


def test_futures_market_data_api_returns_source_aware_metrics(monkeypatch):
    from app import main
    adapter=main.binance_futures_adapter
    monkeypatch.setattr(adapter,"get_mark_price",lambda symbol:{
        "symbol":symbol,"mark_price":100.5,"index_price":100.2,
        "data_status":"verified_recent_futures_mark_price","live_verified":True,
    })
    monkeypatch.setattr(adapter,"get_funding_history",lambda symbol,limit:{
        "records":[{"funding_rate":0.0001,"funding_time":"2026-12-24T00:00:00+00:00"}],
        "data_status":"historical_funding_rates",
    })
    monkeypatch.setattr(adapter,"get_open_interest",lambda symbol:{
        "open_interest_contracts":123.4,"data_status":"verified_recent_open_interest","live_verified":True,
    })
    monkeypatch.setattr(adapter,"get_open_interest_history",lambda symbol,period,limit:{
        "records":[{"sum_open_interest":120,"sum_open_interest_value":12000}],
        "data_status":"historical_open_interest",
    })
    monkeypatch.setattr(adapter,"get_basis_history",lambda symbol,period,limit:{
        "records":[{"basis":0.1,"basis_rate":0.001}],"data_status":"historical_basis",
    })
    response=client.get("/api/v1/futures/BTCUSDT")
    assert response.status_code == 200
    body=response.json()
    assert body["venue"] == "Binance USDⓈ-M Futures"
    assert body["mark_price"]["mark_price"] == 100.5
    assert body["funding_history"]["records"][0]["funding_rate"] == 0.0001
    assert body["open_interest"]["open_interest_contracts"] == 123.4
    assert body["data_quality"]["status"] == "verified"
    assert body["is_trading_signal"] is False
    assert body["execution_enabled"] is False


def test_futures_market_data_api_returns_partial_data_when_one_endpoint_fails(monkeypatch):
    from app import main
    from app.exchanges.binance import ExchangeDataError
    adapter=main.binance_futures_adapter
    monkeypatch.setattr(adapter,"get_mark_price",lambda symbol:{
        "data_status":"verified_recent_futures_mark_price","live_verified":True,
    })
    monkeypatch.setattr(adapter,"get_funding_history",lambda symbol,limit: (_ for _ in ()).throw(ExchangeDataError("rate limited")))
    monkeypatch.setattr(adapter,"get_open_interest",lambda symbol:{
        "data_status":"verified_recent_open_interest","live_verified":True,
    })
    monkeypatch.setattr(adapter,"get_open_interest_history",lambda symbol,period,limit:{"data_status":"historical_open_interest"})
    monkeypatch.setattr(adapter,"get_basis_history",lambda symbol,period,limit:{"data_status":"historical_basis"})
    response=client.get("/api/v1/futures/ETHUSDT")
    assert response.status_code == 200
    assert response.json()["funding_history"]["data_status"] == "unavailable"
    assert response.json()["data_quality"]["status"] == "verified"


def test_futures_market_data_api_rejects_invalid_symbol(monkeypatch):
    from app import main
    monkeypatch.setattr(main.binance_futures_adapter,"get_mark_price",
                        lambda symbol: (_ for _ in ()).throw(ValueError("invalid futures symbol")))
    response=client.get("/api/v1/futures/BTC-USDT")
    assert response.status_code == 422


def test_signal_archive_api_reports_ephemeral_fallback_without_github_token(monkeypatch):
    from app import main
    monkeypatch.delenv("GITHUB_ARCHIVE_TOKEN", raising=False)
    history = client.get("/api/v1/signals/history")
    assert history.status_code == 200
    assert history.json()["data_status"] == "archive_not_configured"
    assert history.json()["durable"] is False
    health = client.get("/api/v1/signals/health")
    assert health.status_code == 200
    assert health.json()["archive"]["archive_configured"] is False
    performance = client.get("/api/v1/signals/performance")
    assert performance.status_code == 200
    assert performance.json()["data_status"] == "archive_not_configured"


def test_signal_archive_api_reads_private_github_archive_when_configured(monkeypatch):
    from app import main
    today = __import__("datetime").datetime.now(__import__("datetime").timezone.utc).date()
    path = f"data/signals/{today:%Y/%m/%d}/runs.json"
    run = {"run_id":"run-test","signals":[{"signal_id":"signal-test","symbol":"BTCUSDT","status":"active"}]}
    day_archive = {"date":today.isoformat(),"runs":[run]}
    monkeypatch.setenv("GITHUB_ARCHIVE_TOKEN","test-read-token")
    monkeypatch.setattr(main.GitHubSignalArchive,"_json_request",lambda self,url:
        {"tree":[{"path":path}],"truncated":False} if "/git/trees/" in url else
        {"encoding":"base64","content":__import__("base64").b64encode(__import__("json").dumps(day_archive).encode()).decode()}
    )
    response=client.get("/api/v1/signals/history?symbol=BTCUSDT")
    assert response.status_code == 200
    assert response.json()["durable"] is True
    assert response.json()["signals"][0]["signal_id"] == "signal-test"
    health = client.get("/api/v1/signals/health")
    assert health.json()["archive"]["reachable"] is True


def test_ai_analyst_api_returns_machine_readable_multi_timeframe_scenarios(monkeypatch):
    from app import main
    candles = []
    for index in range(250):
        close = 100 + index
        candles.append({
            "open": str(close - 0.2), "high": str(close + 1),
            "low": str(close - 1), "close": str(close),
            "volume": "100", "is_closed": True,
        })
    calls = []
    def fake_klines(symbol, interval, limit):
        calls.append((symbol, interval, limit))
        return {
            "exchange": "binance", "symbol": symbol, "timeframe": interval,
            "source": "Binance Spot", "source_url": "https://api.binance.com",
            "received_at": "2026-12-24T12:00:00+00:00",
            "data_status": "historical_ohlcv", "candles": candles,
        }
    monkeypatch.setattr(main.binance_adapter, "get_klines", fake_klines)
    monkeypatch.setattr(main.binance_adapter, "get_recent_trade", lambda symbol: {
        "price": "350", "exchange": "binance", "data_status": "verified_recent_trade",
        "live_verified": True, "source_timestamp": "2026-12-24T12:00:00+00:00",
        "received_at": "2026-12-24T12:00:00+00:00", "source": "Binance recent trade",
    })
    monkeypatch.setattr(main.coinbase_adapter, "get_recent_trade", lambda product: {
        "price": "350.1", "exchange": "coinbase", "data_status": "verified_recent_trade",
        "live_verified": True, "source_timestamp": "2026-12-24T12:00:01+00:00",
        "received_at": "2026-12-24T12:00:01+00:00", "source": "Coinbase recent trade",
    })
    monkeypatch.setattr(main.bybit_adapter, "get_ticker", lambda symbol: {
        "last_price": "350.2", "exchange": "bybit",
        "data_status": "exchange_ticker_snapshot_unverified", "live_verified": False,
    })
    monkeypatch.setattr(main.kraken_adapter, "get_ticker", lambda pair: {
        "last_price": "350.0", "exchange": "kraken",
        "data_status": "exchange_ticker_snapshot_unverified", "live_verified": False,
    })
    response = client.get("/api/v1/analyst/TESTUSDT")
    assert response.status_code == 200
    body = response.json()
    assert [call[1] for call in calls] == ["15m", "1h", "4h", "6h", "1d"]
    assert all(call[2] == 250 for call in calls)
    assert body["report_type"] == "deterministic_ai_ready_market_research"
    assert body["research_status"] == "conditional_scenarios"
    assert body["current_market"]["live_verified"] is True
    assert body["data_quality"]["successful_timeframes"] == 5
    assert body["scenarios"]["bullish"] is not None
    assert body["scenarios"]["bearish"] is not None
    assert body["is_trading_signal"] is False
    assert body["execution_enabled"] is False


def test_market_rankings_route_returns_aggregated_lists(monkeypatch):
    from app import main
    payload = {"top_gainers": [{"id":"btc"}], "top_losers": [], "top_volume": [], "live_verified": False}
    monkeypatch.setattr(main.coingecko_adapter, "get_market_rankings", lambda: payload)
    response = client.get("/api/v1/market/rankings")
    assert response.status_code == 200
    assert response.json()["top_gainers"][0]["id"] == "btc"


def test_global_market_route_returns_provider_snapshot(monkeypatch):
    from app import main
    payload = {"market_cap_usd": 1000, "btc_dominance_pct": 50.0, "live_verified": False}
    monkeypatch.setattr(main.coingecko_adapter, "get_global_market", lambda: payload)
    response = client.get("/api/v1/market/global")
    assert response.status_code == 200
    assert response.json()["btc_dominance_pct"] == 50.0


def test_candles_route_accepts_historical_end_time(monkeypatch):
    from app import main
    captured = {}
    def fake_klines(symbol, interval, limit, **window):
        captured.update({"symbol": symbol, "interval": interval, "limit": limit, **window})
        return {"symbol": symbol, "timeframe": interval, "candles": []}
    monkeypatch.setattr(main.binance_adapter, "get_klines", fake_klines)
    response = client.get("/api/v1/candles/BTCUSDT?interval=1h&limit=80&end_time_ms=1701000000000")
    assert response.status_code == 200
    assert captured["end_time_ms"] == 1701000000000


def test_dashboard_uses_event_time_verified_coinbase_prices_and_periodic_refresh():
    script = client.get("/static/app.js").text
    assert '"/api/v1/last-trade/coinbase/"+asset.product+"?max_age_seconds=30"' in script
    assert '"BTC-USD"' in script and '"ETH-USD"' in script
    assert 'setInterval(()=>{if(!document.hidden)loadPrices();},30000)' in script
    assert "nextPriceRefreshAt" in script
    assert "retryDelays" in script
    assert "LIVE-VERIFIED" in script and "STALE" in script and "UNAVAILABLE" in script
    assert "source_timestamp" in script and "received_at" in script and "freshness?.max_age_ms" in script and "Date.now()-eventMs" in script
    assert "function updateTradeMeta(key)" in script
    assert "Object.keys(displayedTrades).forEach(updateTradeMeta)" in script
    assert 'document.addEventListener("visibilitychange"' in script
    assert '$(key+"-price").textContent="—";' in script
    assert "loadGlobalCoins" in script
    assert '$("chart-interval").addEventListener("change",()=>{chartEndTimeMs=null;loadChart();loadAnalysis();});' in script

def test_bybit_and_kraken_ticker_routes_keep_exchange_identity(monkeypatch):
    from app import main
    monkeypatch.setattr(main.bybit_adapter, "get_ticker", lambda symbol, category: {
        "exchange": "bybit", "symbol": symbol, "category": category,
        "last_price": "65000", "live_verified": False
    })
    monkeypatch.setattr(main.kraken_adapter, "get_ticker", lambda pair: {
        "exchange": "kraken", "symbol": pair, "last_price": "65001", "live_verified": False
    })
    bybit = client.get("/api/v1/market/bybit/BTCUSDT?category=spot")
    kraken = client.get("/api/v1/market/kraken/XBTUSD")
    assert bybit.status_code == 200 and bybit.json()["exchange"] == "bybit"
    assert kraken.status_code == 200 and kraken.json()["exchange"] == "kraken"
    assert bybit.json()["live_verified"] is False
    assert kraken.json()["live_verified"] is False



def test_analyst_cache_does_not_reuse_stale_verified_market_observation():
    from datetime import datetime, timedelta, timezone
    from app.main import _cached_analyst_report_is_fresh

    now = datetime(2026, 12, 24, 12, 30, tzinfo=timezone.utc)
    fresh = {"current_market": {"live_verified": True,
             "source_timestamp": (now - timedelta(seconds=25)).isoformat()}}
    stale = {"current_market": {"live_verified": True,
             "source_timestamp": (now - timedelta(seconds=31)).isoformat()}}
    future = {"current_market": {"live_verified": True,
              "source_timestamp": (now + timedelta(seconds=6)).isoformat()}}
    missing = {"current_market": {"live_verified": True, "source_timestamp": None}}
    unverified = {"current_market": {"live_verified": False, "source_timestamp": None}}

    assert _cached_analyst_report_is_fresh(fresh, now=now) is True
    assert _cached_analyst_report_is_fresh(stale, now=now) is False
    assert _cached_analyst_report_is_fresh(future, now=now) is False
    assert _cached_analyst_report_is_fresh(missing, now=now) is False
    assert _cached_analyst_report_is_fresh(unverified, now=now) is True


def test_chart_has_binance_and_coinbase_venue_selector_with_source_labels():
    page = client.get("/")
    assert page.status_code == 200
    assert 'id="chart-exchange"' in page.text
    assert 'value="binance">Binance Spot' in page.text
    assert 'value="coinbase" selected>Coinbase' in page.text
    assert 'id="chart-source-note"' in page.text
    from pathlib import Path
    script = (Path(__file__).parents[1] / "app" / "web" / "app.js").read_text()
    assert '"/api/v1/candles/coinbase/"+encodeURIComponent(product)' in script
    assert '"4h":"FOUR_HOUR"' in script
    assert '"6h":"SIX_HOUR"' in script
    assert 'Math.min(chartLimit,349)' in script
    assert 'venueSymbol=product' in script
    assert 'USD quote; not the selected USDT venue pair' in script
    assert '$("chart-exchange").addEventListener("change"' in script


def test_chart_latest_window_auto_refreshes_but_historical_view_pauses():
    from pathlib import Path
    script = (Path(__file__).parents[1] / "app" / "web" / "app.js").read_text()
    assert 'setInterval(refreshLatestChart,30000)' in script
    assert 'chartEndTimeMs!==null' in script
    assert 'chartRefreshInProgress' in script
    assert 'last candle forming' in script
    assert 'REST snapshot' in script
    assert 'not latest-trade verification' in script
    assert 'historical window · auto-refresh paused' in script


def test_coin_directory_supports_bounded_watchlist_id_lookup(monkeypatch):
    from app import main
    calls = []
    def fake_directory(**kwargs):
        calls.append(kwargs)
        return {
            "schema_version":"1.0","source":"CoinGecko Demo API",
            "requested_ids":kwargs["ids"],"missing_ids":[],
            "coins":[{"id":"bitcoin","name":"Bitcoin","symbol":"BTC","price_usd":67000,
                      "change_24h_pct":1.5,"live_verified":False}],
            "live_verified":False,
        }
    monkeypatch.setattr(main.coingecko_adapter,"get_directory",fake_directory)
    response=client.get("/api/v1/coins?ids=bitcoin")
    assert response.status_code == 200
    assert calls[0]["ids"] == ["bitcoin"]
    assert response.json()["coins"][0]["id"] == "bitcoin"


def test_coin_directory_rejects_watchlist_ids_with_search_or_too_many():
    assert client.get("/api/v1/coins?ids=bitcoin&search=btc").status_code == 422
    many=",".join(f"coin-{index}" for index in range(51))
    assert client.get("/api/v1/coins?ids="+many).status_code == 422


def test_dashboard_script_guards_optional_refresh_control():
    page = client.get("/")
    script = client.get("/static/app.js")
    assert page.status_code == 200
    assert 'id="refresh"' not in page.text
    assert 'const refreshButton=$("refresh");if(refreshButton)refreshButton.addEventListener' in script.text
    assert 'loadSignalArchive();loadChart();loadAnalysis();loadAnalyst();' in script.text
    assert 'if(coinMatch)loadAnalysis();' in script.text
