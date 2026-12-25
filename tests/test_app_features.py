import pytest
from fastapi.testclient import TestClient

from app import main as main_module
from app.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def clear_analysis_response_caches():
    main_module._BINANCE_ANALYSIS_CACHE.clear()
    main_module._MULTI_TIMEFRAME_CANDLE_CACHE.clear()
    main_module._RESEARCH_SUMMARY_CANDLE_CACHE.clear()


def test_dashboard_and_static_assets_are_served():
    page = client.get("/")
    assert page.status_code == 200
    assert "Crypto Live Data Network" in page.text
    assert "<body>" in page.text
    assert "Search all listed coins" in page.text
    assert 'id="global-coin-rows"' in page.text
    assert 'href="https://coinlore.com/"' in page.text
    assert "Global asset directory and search data provided by" in page.text
    assert 'id="research-refresh"' in page.text
    assert 'id="coin-research-candles"' in page.text
    css = client.get("/static/styles.css")
    assert css.status_code == 200
    assert ".directory-tools" in css.text
    script = client.get("/static/app.js")
    assert script.status_code == 200
    assert "Loading Coinbase candlestick data" in script.text
    assert "canvas.getBoundingClientRect()" in script.text
    assert 'data-open-view="chart"><span>▥</span>Charts</button>' in page.text
    assert 'id="app-home"' in page.text
    assert 'id="resource-menu-toggle"' in page.text
    assert 'id="resource-menu-items"' in page.text
    assert 'class="resource-grid"' not in page.text
    assert 'id="global-search"' in page.text
    assert 'data-open-view="hourly-research"' in page.text
    assert 'id="market-gainers-list"' in page.text
    assert 'id="market-losers-list"' in page.text
    assert "function renderTopMarketMovers(" in script.text
    assert 'id="top-1000"' not in page.text
    assert 'id="market-signals"' in page.text
    assert 'id="market-signal-scenarios"' in page.text
    assert page.text.index('id="overview"') < page.text.index('id="market-signals"') < page.text.index('id="top-coins"') < page.text.index('id="chart"')
    assert 'id="price-chart"' in page.text
    # The landing page is idle. Market providers are queried only after a user
    # opens the relevant research or market workspace; no periodic browser polling.
    assert 'if(id==="markets")loadGlobalCoins();' in script.text
    assert 'if(id==="top-coins")loadTopCoins();' in script.text
    assert 'if(id==="overview"){loadHealth();loadPrices();}' in script.text
    assert "setInterval(" not in script.text
    assert "loadHealth();loadHourlyResearch();loadPrices();loadTopCoins();loadTop1000();loadGlobalCoins();loadExchangeSnapshots();loadHomeSignal();" not in script.text


def test_binance_futures_research_route_is_read_only_and_on_demand(monkeypatch):
    from app import main

    class FakeAdapter:
        def get_research(self, symbol, interval="1h", limit=100):
            return {
                "exchange": "binance_futures", "symbol": symbol.upper(),
                "interval": interval, "requested_candles": limit,
                "live_verified": False, "trading_enabled": False,
                "research_status": "partial", "sections": {},
            }

    monkeypatch.setattr(main, "binance_futures_research_adapter", FakeAdapter())
    response = client.get("/api/v1/research/binance-futures/btcusdt?interval=4h&limit=60")
    assert response.status_code == 200
    body = response.json()
    assert body["exchange"] == "binance_futures"
    assert body["symbol"] == "BTCUSDT"
    assert body["interval"] == "4h"
    assert body["requested_candles"] == 60
    assert body["live_verified"] is False
    assert body["trading_enabled"] is False


def test_binance_futures_research_route_preserves_upstream_http_451(monkeypatch):
    class RestrictedAdapter:
        def get_research(self, symbol, interval="1h", limit=100):
            raise main_module.BinanceFuturesResearchError(
                "Binance USD-M Futures is region restricted.", status_code=451
            )

    monkeypatch.setattr(main_module, "binance_futures_research_adapter", RestrictedAdapter())
    response = client.get("/api/v1/research/binance-futures/BTCUSDT")

    assert response.status_code == 451
    assert response.json()["detail"]["upstream_status"] == 451
    assert response.json()["detail"]["data_status"] == "unavailable"


def test_binance_futures_research_route_rejects_invalid_symbols():
    response = client.get("/api/v1/research/binance-futures/BTCUSDT!")
    assert response.status_code == 422


def test_data_quality_reports_two_exchange_sources_and_global_catalogue():
    response = client.get("/api/v1/data-quality")
    assert response.status_code == 200
    body = response.json()
    assert body["sources_configured"] == 7
    assert {item["exchange"] for item in body["sources"] if "exchange" in item} == {"binance", "binance_futures", "coinbase", "bybit", "kraken"}
    assert {item.get("provider") for item in body["sources"] if "provider" in item} == {"coinpaprika", "coinlore"}
    assert body["live_verified"] is False


def test_global_coin_directory_route_uses_keyless_coinlore_search(monkeypatch):
    from app import main
    monkeypatch.setattr(main.coinlore_adapter, "get_directory", lambda **kwargs: {
        "schema_version": "1.0", "catalogue_count": None, "total": 1,
        "page": 1, "limit": 20, "pages": 1, "search_limited": True,
        "source": "CoinLore API v2 (keyless global catalogue)",
        "price_data_status": "aggregated_not_exchange_specific", "live_verified": False,
        "coins": [{"id": "90", "name": "Bitcoin", "symbol": "BTC",
                   "price_usd": "67000", "change_24h_pct": "1.0",
                   "data_status": "aggregated_price", "live_verified": False}],
    })
    response = client.get("/api/v1/coins?search=btc&page=1&limit=50")
    assert response.status_code == 200
    body = response.json()
    assert body["search_limited"] is True
    assert body["coins"][0]["id"] == "90"
    assert body["source"].startswith("CoinLore")
    assert body["live_verified"] is False



def test_top_market_cap_route_returns_exactly_100_aggregated_assets(monkeypatch):
    from app import main
    rows = [{
        "id": f"asset-{i}", "name": f"Asset {i}", "symbol": f"A{i}",
        "market_cap_rank": i, "price_usd": 100 - i,
        "market_cap_usd": 1000000 - i, "change_24h_pct": 1.5,
        "source_timestamp": "2026-12-24T00:00:00+00:00",
        "received_at": "2026-12-24T00:00:01+00:00",
        "data_status": "aggregated_market_data", "live_verified": False,
    } for i in range(1, 101)]
    monkeypatch.setattr(main.coinpaprika_adapter, "get_top_market_cap", lambda **kwargs: {
        "schema_version": "1.0", "source": "CoinPaprika Free API",
        "sort": "market_cap_desc", "limit": 100,
        "data_status": "aggregated_not_exchange_specific",
        "live_verified": False, "coins": rows,
    })
    response = client.get("/api/v1/coins/top-market-cap")
    assert response.status_code == 200
    body = response.json()
    assert len(body["coins"]) == 100
    assert [coin["market_cap_rank"] for coin in body["coins"]] == list(range(1, 101))
    assert body["live_verified"] is False
    assert all(coin["live_verified"] is False for coin in body["coins"])
    assert body["market_movers"]["universe"] == "Top 100 by market capitalization"
    assert isinstance(body["market_movers"]["gainers"], list)
    assert isinstance(body["market_movers"]["losers"], list)




def test_coingecko_top_market_cap_adapter_requests_ranked_usd_batch_and_caches():
    import json
    from urllib.parse import parse_qs, urlparse
    from app.exchanges.coingecko import CoinGeckoAdapter

    calls = []
    payload = [{
        "id": f"asset-{i}", "name": f"Asset {i}", "symbol": f"a{i}",
        "market_cap_rank": i, "current_price": 100 - i,
        "market_cap": 1000000 - i, "total_volume": 50000,
        "price_change_percentage_24h": 1.25,
        "last_updated": "2026-12-24T00:00:00.000Z",
    } for i in range(1, 11)]

    def fake_http_get(url, timeout):
        calls.append(url)
        params = parse_qs(urlparse(url).query)
        assert params["order"] == ["market_cap_desc"]
        assert params["vs_currency"] == ["usd"]
        assert params["per_page"] == ["10"]
        assert params["price_change_percentage"] == ["24h"]
        return json.dumps(payload).encode()

    adapter = CoinGeckoAdapter(http_get=fake_http_get, api_key="test-key")
    first = adapter.get_top_market_cap()
    second = adapter.get_top_market_cap()
    assert len(calls) == 1
    assert first["cache_status"] == "fresh"
    assert second["cache_status"] == "cached"
    assert len(first["coins"]) == 10
    assert [row["market_cap_rank"] for row in first["coins"]] == list(range(1, 11))
    assert first["coins"][0]["symbol"] == "A1"
    assert first["coins"][0]["live_verified"] is False
    assert first["coins"][0]["source_timestamp"] == "2026-12-24T00:00:00.000Z"


def test_coingecko_top_market_cap_adapter_rejects_incomplete_provider_batch():
    import json
    import pytest
    from app.exchanges.coingecko import CoinGeckoAdapter, CoinGeckoDataError

    adapter = CoinGeckoAdapter(http_get=lambda url, timeout: json.dumps([{"id": "bitcoin"}]).encode(),
                               api_key="test-key")
    with pytest.raises(CoinGeckoDataError, match="incomplete top-ten"):
        adapter.get_top_market_cap()



def test_global_coin_directory_route_preserves_numeric_provider_id_search(monkeypatch):
    from app import main
    captured = {}

    def fake_directory(**kwargs):
        captured.update(kwargs)
        return {
            "schema_version": "1.0", "source": "CoinLore API v2",
            "search": kwargs["search"], "page": 1, "limit": 20,
            "total": 1, "pages": 1, "search_limited": True,
            "price_data_status": "aggregated_not_exchange_specific",
            "live_verified": False,
            "coins": [{
                "id": "90", "name": "Bitcoin", "symbol": "BTC",
                "price_usd": 67000.0, "data_status": "aggregated_market_data",
                "live_verified": False,
            }],
        }

    monkeypatch.setattr(main.coinlore_adapter, "get_directory", fake_directory)
    response = client.get("/api/v1/coins?search=90")

    assert response.status_code == 200
    assert captured["search"] == "90"
    assert response.json()["coins"][0]["id"] == "90"
    assert response.json()["coins"][0]["name"] == "Bitcoin"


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


def test_assistant_html_snapshot_is_uncached_and_contains_readable_json(monkeypatch):
    from app import main
    monkeypatch.setattr(main, "get_research_summary", lambda symbol, interval, limit: {
        "schema_version": "1.0", "generated_at": "2026-12-24T12:00:00+00:00",
        "request": {"symbol": symbol, "timeframe": interval, "requested_candles": limit},
        "market_observation": {"price": "90000", "live_verified": True},
        "technical_analysis": {"trend": "bullish"},
    })
    response = client.get("/assistant/market/BTCUSDT?interval=15m&limit=100")
    assert response.status_code == 200
    assert response.headers["cache-control"].startswith("no-store")
    assert 'id="market-snapshot-readable"' in response.text
    assert 'id="market-snapshot-json"' in response.text
    assert "BTCUSDT" in response.text
    assert "90000" in response.text
    assert "live_verified" in response.text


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
    monkeypatch.setattr(main.binance_adapter, "get_recent_trade", lambda symbol: {
        "exchange": "binance", "symbol": symbol, "price": "160", "live_verified": True,
        "source_timestamp": "2026-01-01T00:00:02+00:00",
    })
    response=client.get("/api/v1/analysis/multi-timeframe/BTCUSDT?limit=60")
    assert response.status_code == 200
    body=response.json()
    assert [item["timeframe"] for item in body["timeframes"]] == ["1h","4h","1d"]
    assert all(item["live_verified"] is False for item in body["timeframes"])
    assert all("analysis" in item for item in body["timeframes"])
    assert body["market_observation"]["live_verified"] is True
    assert body["live_verified"] is True

def test_shareable_coin_page_accepts_valid_binance_pair():
    response=client.get("/coin/BTCUSDT")
    assert response.status_code == 200
    assert "Market candles" in response.text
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


def test_dashboard_uses_coinbase_event_time_prices_without_background_polling():
    script = client.get("/static/app.js").text
    assert '"/api/v1/last-trade/coinbase/"+asset.product+"?max_age_seconds=30"' in script
    assert '"BTC-USD"' in script and '"ETH-USD"' in script
    assert "setInterval(" not in script
    assert 'if(id==="overview"){loadHealth();loadPrices();}' in script
    assert 'if(id==="chart"&&!chartLoading)loadChart();' in script
    assert "LIVE-VERIFIED" in script and "STALE" in script and "UNAVAILABLE" in script
    assert "source_timestamp" in script and "received_at" in script and "freshness?.age_ms" in script
    assert 'if($("research-refresh"))$("research-refresh").addEventListener("click",()=>loadHourlyResearch(true));' in script
    assert "loadGlobalCoins" in script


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




def test_top_10000_market_cap_route_returns_10000_cached_ranked_assets(monkeypatch):
    from app import main
    rows = [{
        "id": i, "name": f"Asset {i}", "symbol": f"A{i}",
        "market_cap_rank": i, "price_usd": 1000-i,
        "market_cap_usd": 1000000-i, "change_24h_pct": 1.0,
        "source_timestamp": "2026-12-24T00:00:00+00:00",
        "received_at": "2026-12-24T00:00:01+00:00",
        "data_status": "aggregated_market_data", "live_verified": False,
    } for i in range(1, 10001)]
    monkeypatch.setattr(main.coinlore_adapter, "get_cached_top_market_cap", lambda: {
        "schema_version": "1.0", "source": "CoinLore API",
        "sort": "market_cap_desc", "limit": 10000,
        "data_status": "aggregated_not_exchange_specific",
        "live_verified": False, "coins": rows,
    })
    monkeypatch.setattr(main.coinlore_adapter, "get_top_market_cap", lambda: (_ for _ in ()).throw(AssertionError("GET must not fetch")))
    response = client.get("/api/v1/coins/top-market-cap-10000")
    assert response.status_code == 200
    body = response.json()
    assert len(body["coins"]) == 10000
    assert [coin["market_cap_rank"] for coin in body["coins"]] == list(range(1, 10001))
    assert body["live_verified"] is False


def test_top_10000_snapshot_get_returns_202_without_starting_or_fetching_when_cache_missing(monkeypatch):
    from app import main
    monkeypatch.setattr(main.coinlore_adapter, "get_cached_top_market_cap", lambda: None)
    monkeypatch.setattr(main.coinlore_adapter, "refresh_status", lambda: {"status": "idle", "pages_completed": 0})
    monkeypatch.setattr(main.coinlore_adapter, "get_top_market_cap", lambda: (_ for _ in ()).throw(AssertionError("GET must not fetch")))
    monkeypatch.setattr(main.coinlore_adapter, "start_background_refresh", lambda **kwargs: (_ for _ in ()).throw(AssertionError("GET must not start refresh")))
    response = client.get("/api/v1/coins/top-market-cap-10000")
    assert response.status_code == 202
    assert response.json()["status"] == "not_ready"
    assert response.json()["refresh_status"]["status"] == "idle"


def test_top_10000_status_is_read_only_and_reports_progress(monkeypatch):
    from app import main
    monkeypatch.setattr(main.coinlore_adapter, "refresh_status", lambda: {
        "status": "refreshing", "pages_completed": 12, "pages_total": 100,
        "progress_pct": 12, "error": None,
    })
    monkeypatch.setattr(main.coinlore_adapter, "start_background_refresh", lambda **kwargs: (_ for _ in ()).throw(AssertionError("status GET must not start refresh")))
    monkeypatch.setattr(main.coinlore_adapter, "get_cached_top_market_cap", lambda: None)
    response = client.get("/api/v1/coins/top-market-cap-10000/status")
    assert response.status_code == 200
    assert response.json()["status"] == "refreshing"
    assert response.json()["pages_completed"] == 12


def test_top_10000_status_returns_cached_snapshot_when_ready(monkeypatch):
    from app import main
    snapshot = {"coins": [{"id": "90"}], "cache_status": "cached"}
    monkeypatch.setattr(main.coinlore_adapter, "refresh_status", lambda: {"status": "ready", "pages_completed": 100})
    monkeypatch.setattr(main.coinlore_adapter, "get_cached_top_market_cap", lambda: snapshot)
    monkeypatch.setattr(main.coinlore_adapter, "get_top_market_cap", lambda: (_ for _ in ()).throw(AssertionError("status GET must not fetch")))
    response = client.get("/api/v1/coins/top-market-cap-10000/status")
    assert response.status_code == 200
    assert response.json()["snapshot"] == snapshot


def test_top_10000_refresh_endpoint_allows_explicit_retry(monkeypatch):
    from app import main
    received = {}
    def restart(*, force=False):
        received["force"] = force
        return {"status": "refreshing", "pages_completed": 0, "pages_total": 100}
    monkeypatch.setattr(main.coinlore_adapter, "start_background_refresh", restart)
    response = client.post("/api/v1/coins/top-market-cap-10000/refresh")
    assert response.status_code == 200
    assert response.json()["status"] == "refreshing"
    assert received["force"] is True


def test_coin_research_api_returns_source_sections(monkeypatch):
    from app import main
    sample = {
        "schema_version": "1.0", "asset_id": "90",
        "source": "CoinLore API", "data_status": "partial",
        "live_verified": False, "available_sections": ["quote"],
        "unavailable_sections": ["profile"],
        "sections": {
            "quote": {"status": "available", "data": [{"name": "Bitcoin"}]},
            "profile": {"status": "unavailable", "error": "not found"},
            "mcp_research": {"status": "available", "data": {"summary": "Research report"}},
        },
    }
    monkeypatch.setattr(main.coinlore_adapter, "get_coin_research", lambda coin_id: sample)
    response = client.get("/api/v1/coin-research/90")
    assert response.status_code == 200
    assert response.json()["asset_id"] == "90"
    assert response.json()["sections"]["quote"]["status"] == "available"
    assert response.json()["sections"]["mcp_research"]["data"]["summary"] == "Research report"
    assert response.json()["live_verified"] is False


def test_coin_research_api_rejects_invalid_provider_id():
    response = client.get("/api/v1/coin-research/not-a-provider-id")
    assert response.status_code == 422


def test_asset_research_page_is_shareable():
    response = client.get("/asset/90?rank=1")
    assert response.status_code == 200
    assert "coin-research" in response.text
    invalid = client.get("/asset/not-an-id")
    assert invalid.status_code == 404


def test_multi_timeframe_uses_bybit_only_for_failed_binance_interval(monkeypatch):
    from app import main
    from app.exchanges.binance import ExchangeDataError

    candles = []
    for i in range(60):
        close = 100 + i
        candles.append({
            "open": str(close - 0.5), "high": str(close + 1), "low": str(close - 1),
            "close": str(close), "volume": "10", "open_time": str(i), "close_time": str(i + 1),
        })

    def binance_klines(symbol, interval, limit):
        if interval == "4h":
            raise ExchangeDataError("Binance unavailable", status_code=503)
        return {
            "exchange": "binance", "symbol": symbol, "timeframe": interval,
            "source": "Binance test", "source_url": "https://example.invalid/binance",
            "received_at": "2026-01-01T00:00:01+00:00", "data_status": "timestamped_candles",
            "live_verified": False, "candles": candles[:limit],
        }

    def bybit_klines(symbol, interval, limit, category="spot"):
        return {
            "exchange": "bybit", "symbol": symbol, "timeframe": interval,
            "source": "Bybit test", "source_url": "https://example.invalid/bybit",
            "received_at": "2026-01-01T00:00:02+00:00",
            "source_timestamp": "2026-01-01T00:00:00+00:00", "source_age_ms": 2000,
            "data_status": "timestamped_candles",
            "live_verified": False, "candles": candles[:limit],
        }

    monkeypatch.setattr(main.binance_adapter, "get_klines", binance_klines)
    monkeypatch.setattr(main.bybit_adapter, "get_klines", bybit_klines)
    response = client.get("/api/v1/analysis/multi-timeframe/BTCUSDT?limit=60")
    assert response.status_code == 200
    body = response.json()
    assert body["exchange"] == "mixed"
    assert body["fallback_used"] is True
    assert [item["exchange"] for item in body["timeframes"]] == ["binance", "bybit", "binance"]
    assert body["timeframes"][1]["fallback"]["used"] is True
    assert body["timeframes"][1]["fallback"]["primary_upstream_status"] == 503
    assert body["timeframes"][1]["source_timestamp"] == "2026-01-01T00:00:00+00:00"
    assert all(item["live_verified"] is False for item in body["timeframes"])

def test_research_summary_uses_bybit_candles_without_mixing_binance_trade(monkeypatch):
    from app import main
    from app.exchanges.binance import ExchangeDataError

    candles = []
    for i in range(60):
        close = 100 + i
        candles.append({
            "open": str(close - 0.5), "high": str(close + 1), "low": str(close - 1),
            "close": str(close), "volume": "10",
            "open_time": f"2026-01-01T{i % 24:02d}:00:00+00:00",
            "close_time": f"2026-01-01T{i % 24:02d}:59:59+00:00",
        })

    monkeypatch.setattr(main.binance_adapter, "get_recent_trade",
                        lambda symbol: (_ for _ in ()).throw(ExchangeDataError("Binance trade unavailable", status_code=503)))
    monkeypatch.setattr(main.binance_adapter, "get_klines",
                        lambda symbol, interval, limit: (_ for _ in ()).throw(ExchangeDataError("Binance candles unavailable", status_code=503)))
    monkeypatch.setattr(main.bybit_adapter, "get_klines", lambda symbol, interval, limit, category="spot": {
        "exchange": "bybit", "symbol": symbol, "timeframe": interval,
        "source": "Bybit test", "source_url": "https://example.invalid/bybit",
        "received_at": "2026-01-01T01:00:00+00:00",
        "source_timestamp": "2026-01-01T00:59:59+00:00", "source_age_ms": 1000,
        "timestamp_semantics": "Bybit candle bucket time", "data_status": "timestamped_candles",
        "live_verified": False, "candles": candles[:limit],
    })
    response = client.get("/api/v1/research/summary/BTCUSDT?interval=1h&limit=50")
    assert response.status_code == 200
    body = response.json()
    assert body["request"]["exchange"] == "bybit"
    assert body["request"]["fallback_used"] is True
    assert body["market_observation"] is None
    assert body["candle_window"]["exchange"] == "bybit"
    assert body["candle_window"]["fallback"]["used"] is True
    assert body["candle_window"]["source_timestamp"] == "2026-01-01T00:59:59+00:00"
    assert body["data_quality"]["recent_trade_live_verified"] is False
    assert body["data_quality"]["status"] == "bybit_candles_unverified"

def test_bybit_candle_api_route_keeps_venue_and_historical_status(monkeypatch):
    from app import main

    monkeypatch.setattr(main.bybit_adapter, "get_klines", lambda symbol, interval, limit, category="spot": {
        "exchange": "bybit", "symbol": symbol, "category": category, "timeframe": interval,
        "source": "Bybit test", "source_url": "https://example.invalid/bybit",
        "received_at": "2026-01-01T00:00:00+00:00",
        "source_timestamp": "2026-01-01T00:00:00+00:00", "source_age_ms": 0,
        "timestamp_semantics": "Candle bucket opening time",
        "data_status": "timestamped_candles", "live_verified": False,
        "candles": [{"open": "100", "high": "101", "low": "99", "close": "100", "volume": "10"}],
    })
    response = client.get("/api/v1/candles/bybit/BTCUSDT?interval=1h&limit=50")
    assert response.status_code == 200
    body = response.json()
    assert body["exchange"] == "bybit"
    assert body["category"] == "spot"
    assert body["data_status"] == "timestamped_candles"
    assert body["source_timestamp"] == "2026-01-01T00:00:00+00:00"
    assert body["live_verified"] is False

def test_multi_timeframe_candles_alone_never_claim_fresh_trade_verification(monkeypatch):
    from app import main

    candles = []
    for i in range(60):
        close = 100 + i
        candles.append({
            "open": str(close - 0.5), "high": str(close + 1), "low": str(close - 1),
            "close": str(close), "volume": "10", "open_time": str(i), "close_time": str(i + 1),
        })
    monkeypatch.setattr(main.binance_adapter, "get_klines", lambda symbol, interval, limit: {
        "exchange": "binance", "symbol": symbol, "timeframe": interval,
        "source": "Binance test", "source_url": "https://example.invalid",
        "received_at": "2026-01-01T00:00:01+00:00",
        "data_status": "timestamped_candles", "live_verified": False,
        "candles": candles[:limit],
    })
    monkeypatch.setattr(main.binance_adapter, "get_recent_trade", lambda symbol: {
        "exchange": "binance", "symbol": symbol, "price": "160", "live_verified": False,
        "data_status": "stale", "source_timestamp": "2025-12-31T23:00:00+00:00",
    })
    response = client.get("/api/v1/analysis/multi-timeframe/BTCUSDT?limit=60")
    assert response.status_code == 200
    body = response.json()
    assert body["live_verified"] is False
    assert body["market_observation"]["live_verified"] is False


def test_top_10000_refresh_retry_cooldown_returns_429_and_retry_after(monkeypatch):
    from app import main

    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    monkeypatch.setattr(
        main.coinlore_adapter,
        "start_background_refresh",
        lambda force=False: {"status": "cooldown", "retry_after_seconds": 75},
    )
    response = client.post("/api/v1/coins/top-market-cap-10000/refresh")
    assert response.status_code == 429
    assert response.headers["retry-after"] == "75"
    assert response.json()["detail"]["status"] == "cooldown"
    assert response.json()["detail"]["retry_after_seconds"] == 75


def _cache_test_candles(limit=60):
    candles = []
    for index in range(limit):
        close = 100 + index
        candles.append({
            "open": str(close - 0.5), "high": str(close + 1),
            "low": str(close - 1), "close": str(close), "volume": "10",
            "open_time": str(index), "close_time": str(index + 1),
        })
    return candles


def _cache_test_market(symbol, interval, limit):
    return {
        "exchange": "binance", "symbol": symbol.upper(), "timeframe": interval,
        "source": "test Binance Spot candles", "source_url": "https://example.invalid",
        "received_at": "2026-12-25T12:00:00+00:00",
        "source_timestamp": "2026-12-25T11:59:59+00:00",
        "timestamp_semantics": "test candle boundary",
        "data_status": "timestamped_candles", "live_verified": False,
        "candles": _cache_test_candles(limit),
    }


def test_binance_analysis_route_caches_historical_candles(monkeypatch):
    calls = []
    monkeypatch.setattr(
        main_module.binance_adapter, "get_klines",
        lambda symbol, interval, limit: calls.append((symbol, interval, limit))
        or _cache_test_market(symbol, interval, limit),
    )
    first = client.get("/api/v1/analysis/binance/BTCUSDT?interval=1h&limit=60")
    second = client.get("/api/v1/analysis/binance/BTCUSDT?interval=1h&limit=60")

    assert first.status_code == second.status_code == 200
    assert first.json()["candle_cache_status"] == "fresh"
    assert second.json()["candle_cache_status"] == "cached"
    assert second.json()["candle_cache_age_seconds"] >= 0
    assert len(calls) == 1


def test_multi_timeframe_cache_reuses_candles_but_fetches_a_fresh_trade_each_time(monkeypatch):
    candle_calls = []
    trade_calls = []

    def fake_klines(symbol, interval, limit):
        candle_calls.append(interval)
        return _cache_test_market(symbol, interval, limit)

    def fake_trade(symbol):
        trade_calls.append(symbol)
        return {
            "exchange": "binance", "symbol": symbol.upper(),
            "price": str(160 + len(trade_calls)), "live_verified": True,
            "data_status": "verified_recent_trade",
            "source_timestamp": "2026-12-25T12:00:00+00:00",
            "received_at": "2026-12-25T12:00:01+00:00",
        }

    monkeypatch.setattr(main_module.binance_adapter, "get_klines", fake_klines)
    monkeypatch.setattr(main_module.binance_adapter, "get_recent_trade", fake_trade)
    first = client.get("/api/v1/analysis/multi-timeframe/BTCUSDT?limit=60")
    second = client.get("/api/v1/analysis/multi-timeframe/BTCUSDT?limit=60")

    assert first.status_code == second.status_code == 200
    assert first.json()["candle_cache_status"] == "fresh"
    assert second.json()["candle_cache_status"] == "cached"
    assert len(candle_calls) == 3
    assert len(trade_calls) == 2
    assert second.json()["market_observation"]["price"] == "162"
    assert second.json()["live_verified"] is True


def test_research_summary_cache_reuses_candles_but_refreshes_recent_trade(monkeypatch):
    candle_calls = []
    trade_calls = []

    def fake_klines(symbol, interval, limit):
        candle_calls.append((symbol, interval, limit))
        return _cache_test_market(symbol, interval, limit)

    def fake_trade(symbol):
        trade_calls.append(symbol)
        return {
            "exchange": "binance", "symbol": symbol.upper(),
            "price": str(170 + len(trade_calls)), "live_verified": True,
            "data_status": "verified_recent_trade",
            "source_timestamp": "2026-12-25T12:00:00+00:00",
            "received_at": "2026-12-25T12:00:01+00:00",
            "freshness": {"age_ms": 1000},
        }

    monkeypatch.setattr(main_module.binance_adapter, "get_klines", fake_klines)
    monkeypatch.setattr(main_module.binance_adapter, "get_recent_trade", fake_trade)
    first = client.get("/api/v1/research/summary/BTCUSDT?interval=1h&limit=60")
    second = client.get("/api/v1/research/summary/BTCUSDT?interval=1h&limit=60")

    assert first.status_code == second.status_code == 200
    assert first.json()["request"]["candle_cache_status"] == "fresh"
    assert second.json()["request"]["candle_cache_status"] == "cached"
    assert len(candle_calls) == 1
    assert len(trade_calls) == 2
    assert second.json()["market_observation"]["price"] == "172"
    assert second.json()["data_quality"]["recent_trade_live_verified"] is True


def test_analysis_caches_use_symbol_interval_and_limit_as_distinct_keys(monkeypatch):
    calls = []
    monkeypatch.setattr(
        main_module.binance_adapter, "get_klines",
        lambda symbol, interval, limit: calls.append((symbol, interval, limit))
        or _cache_test_market(symbol, interval, limit),
    )
    first = client.get("/api/v1/analysis/binance/BTCUSDT?interval=1h&limit=60")
    same_key = client.get("/api/v1/analysis/binance/BTCUSDT?interval=1h&limit=60")
    other_interval = client.get("/api/v1/analysis/binance/BTCUSDT?interval=4h&limit=60")
    other_limit = client.get("/api/v1/analysis/binance/BTCUSDT?interval=1h&limit=100")

    assert all(response.status_code == 200 for response in (first, same_key, other_interval, other_limit))
    assert len(calls) == 3


def test_request_budget_metrics_endpoint_is_hidden_in_public_mode(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    response = client.get("/api/v1/ops/request-budgets")
    assert response.status_code == 404


def test_request_budget_metrics_endpoint_requires_private_auth(monkeypatch):
    import base64

    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setenv("APP_ACCESS_USERNAME", "owner")
    monkeypatch.setenv("APP_ACCESS_PASSWORD", "test-password-with-more-than-16-chars")

    unauthenticated = client.get("/api/v1/ops/request-budgets")
    assert unauthenticated.status_code == 401

    token = base64.b64encode(b"owner:test-password-with-more-than-16-chars").decode("ascii")
    response = client.get(
        "/api/v1/ops/request-budgets",
        headers={"Authorization": f"Basic {token}"},
    )

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert body["scope"] == "all_visitors_on_this_instance"
    assert body["process_local"] is True
    assert "coin-research" in body["budgets"]
    assert "analysis-candles" in body["budgets"]
    assert body["budgets"]["coin-research"]["allowed_total"] >= 0



def test_top_market_movers_exclude_stale_stablecoin_duplicate_and_invalid_rows():
    from datetime import datetime, timedelta, timezone
    from app.main import _build_top_market_movers

    now = datetime.now(timezone.utc)
    def row(asset_id, symbol, change, *, price=10, timestamp=None):
        return {
            "id": asset_id, "name": asset_id, "symbol": symbol,
            "price_usd": price, "change_24h_pct": change,
            "source_timestamp": (timestamp or now).isoformat(),
            "market_cap_rank": 1,
        }

    coins = [
        row("btc", "BTC", 12.5),
        row("ada", "ADA", 12.5),
        row("eth", "ETH", -8.0),
        row("sol", "SOL", 4.0),
        row("usdt", "USDT", 99.0),
        row("old", "OLD", 40.0, timestamp=now - timedelta(minutes=16)),
        row("zero", "ZERO", 3.0, price=0),
        row("dup-a", "DUP", 7.0),
        row("dup-b", "DUP", -7.0),
        row("btc", "BTC", 13.0),
        row("bad-time", "TIME", 5.0, timestamp=now),
        row("future", "FUT", 6.0, timestamp=now + timedelta(minutes=5)),
        row("flat", "FLAT", 0.0),
    ]
    coins[-1]["source_timestamp"] = "not-a-timestamp"

    result = _build_top_market_movers(coins, now=now)

    assert [coin["symbol"] for coin in result["gainers"]] == ["ADA", "BTC", "SOL"]
    assert [coin["symbol"] for coin in result["losers"]] == ["ETH"]
    assert result["excluded"]["stablecoins"] == 1
    assert result["excluded"]["stale"] == 1
    assert result["excluded"]["missing_or_invalid_price"] == 1
    assert result["excluded"]["ambiguous_symbols"] == 2
    assert result["excluded"]["duplicate_ids"] == 1
    assert result["excluded"]["missing_or_invalid_timestamp"] == 1
    assert result["excluded"]["future_timestamps"] == 1
    assert result["excluded"]["unchanged"] == 1


def test_top_market_movers_ignore_boolean_and_non_finite_metrics():
    from datetime import datetime, timezone
    from app.main import _build_top_market_movers

    now = datetime.now(timezone.utc)
    base = {
        "name": "Example", "symbol": "EX", "source_timestamp": now.isoformat(),
        "market_cap_rank": 1,
    }
    coins = [
        {**base, "id": "bool-price", "symbol": "BPR", "price_usd": True, "change_24h_pct": 1},
        {**base, "id": "nan-change", "symbol": "NAN", "price_usd": 1, "change_24h_pct": float("nan")},
        {**base, "id": "infinite-change", "symbol": "INF", "price_usd": 1, "change_24h_pct": float("inf")},
    ]

    result = _build_top_market_movers(coins, now=now)

    assert result["gainers"] == []
    assert result["losers"] == []
    assert result["excluded"]["missing_or_invalid_price"] == 1
    assert result["excluded"]["missing_or_invalid_change"] == 2



def test_top_market_cap_coinlore_fallback_also_includes_market_movers(monkeypatch):
    from datetime import datetime, timedelta, timezone

    now = datetime.now(timezone.utc)
    rows = [
        {
            "id": "fallback-up", "name": "Fallback Up", "symbol": "FUP",
            "price_usd": 2.5, "change_24h_pct": 8.0,
            "source_timestamp": now.isoformat(), "received_at": now.isoformat(),
            "data_status": "aggregated_market_data", "live_verified": False,
        },
        {
            "id": "fallback-down", "name": "Fallback Down", "symbol": "FDN",
            "price_usd": 1.5, "change_24h_pct": -6.0,
            "source_timestamp": (now - timedelta(minutes=2)).isoformat(),
            "received_at": now.isoformat(),
            "data_status": "aggregated_market_data", "live_verified": False,
        },
    ]

    def fail_coinpaprika(**kwargs):
        raise main_module.CoinPaprikaDataError("CoinPaprika temporarily unavailable.")

    monkeypatch.setattr(main_module.coinpaprika_adapter, "get_top_market_cap", fail_coinpaprika)
    monkeypatch.setattr(main_module.coinlore_adapter, "get_directory", lambda **kwargs: {
        "source": "CoinLore API v2", "coins": rows, "live_verified": False,
    })

    response = client.get("/api/v1/coins/top-market-cap")

    assert response.status_code == 200
    payload = response.json()
    assert payload["fallback_for"] == "CoinPaprika Top 100"
    assert [row["symbol"] for row in payload["market_movers"]["gainers"]] == ["FUP"]
    assert [row["symbol"] for row in payload["market_movers"]["losers"]] == ["FDN"]



def test_top_market_movers_return_empty_and_partial_results_without_filling_invalid_rows():
    from datetime import datetime, timezone
    from app.main import _build_top_market_movers

    now = datetime.now(timezone.utc)
    empty = _build_top_market_movers([], now=now)
    assert empty["gainers"] == []
    assert empty["losers"] == []
    assert empty["eligible_assets"] == 0

    valid = {
        "id": "valid", "name": "Valid Coin", "symbol": "VAL",
        "price_usd": 2.5, "change_24h_pct": 4.0,
        "source_timestamp": now.isoformat(),
    }
    missing_price = {
        **valid, "id": "missing-price", "symbol": "NOPRICE",
        "price_usd": None, "change_24h_pct": 80.0,
    }
    missing_change = {
        **valid, "id": "missing-change", "symbol": "NOCHANGE",
        "change_24h_pct": None,
    }
    missing_timestamp = {
        **valid, "id": "missing-time", "symbol": "NOTIME",
        "source_timestamp": None,
    }
    partial = _build_top_market_movers(
        [valid, missing_price, missing_change, missing_timestamp], now=now
    )
    assert [row["symbol"] for row in partial["gainers"]] == ["VAL"]
    assert partial["losers"] == []
    assert partial["eligible_assets"] == 1
    assert partial["excluded"]["missing_or_invalid_price"] == 1
    assert partial["excluded"]["missing_or_invalid_change"] == 1
    assert partial["excluded"]["missing_or_invalid_timestamp"] == 1


def test_top_market_movers_never_return_more_than_ten_per_side_and_sort_ties_deterministically():
    from datetime import datetime, timezone
    from app.main import _build_top_market_movers

    now = datetime.now(timezone.utc)
    coins = []
    for index in range(15):
        coins.append({
            "id": f"up-{index}", "name": f"Up {index}", "symbol": f"UP{index:02d}",
            "price_usd": 1 + index, "change_24h_pct": 20 - index,
            "source_timestamp": now.isoformat(),
        })
        coins.append({
            "id": f"down-{index}", "name": f"Down {index}", "symbol": f"DN{index:02d}",
            "price_usd": 1 + index, "change_24h_pct": -20 + index,
            "source_timestamp": now.isoformat(),
        })
    result = _build_top_market_movers(coins, now=now)
    assert len(result["gainers"]) == 10
    assert len(result["losers"]) == 10
    assert [row["change_24h_pct"] for row in result["gainers"]] == list(range(20, 10, -1))
    assert [row["change_24h_pct"] for row in result["losers"]] == list(range(-20, -10))


def test_top_market_cap_returns_unavailable_when_both_provider_sources_fail(monkeypatch):
    def fail_primary(**kwargs):
        raise main_module.CoinPaprikaDataError("CoinPaprika unavailable.")

    def fail_fallback(**kwargs):
        raise main_module.CoinLoreDataError("CoinLore unavailable.", status_code=503)

    monkeypatch.setattr(main_module.coinpaprika_adapter, "get_top_market_cap", fail_primary)
    monkeypatch.setattr(main_module.coinlore_adapter, "get_directory", fail_fallback)

    response = client.get("/api/v1/coins/top-market-cap")

    assert response.status_code == 503
    payload = response.json()["detail"]
    assert payload["data_status"] == "unavailable"
    assert payload["source"] == "coinpaprika_and_coinlore"
    assert "temporarily unavailable" in payload["message"]
