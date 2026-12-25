import pytest
from datetime import datetime, timezone
from fastapi.testclient import TestClient

from app import main as main_module
from app.main import app

client = TestClient(app)


def _research_test_candles(server_time_ms, count=60):
    interval_ms = 3_600_000
    current_open_ms = (server_time_ms // interval_ms) * interval_ms
    first_open_ms = current_open_ms - (count - 1) * interval_ms
    candles = []
    for index in range(count):
        open_ms = first_open_ms + index * interval_ms
        close_ms = open_ms + interval_ms - 1
        close = 100.0 + index
        candles.append({
            "open": str(close - 0.5), "high": str(close + 1),
            "low": str(close - 1), "close": str(close), "volume": "10",
            "open_time": datetime.fromtimestamp(open_ms / 1000, timezone.utc).isoformat(),
            "close_time": datetime.fromtimestamp(close_ms / 1000, timezone.utc).isoformat(),
            "is_closed": close_ms < server_time_ms,
        })
    return candles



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
    assert 'id:"top-gainers"' not in script.text
    assert 'id:"top-losers"' not in script.text
    assert 'id="top-gainers-rows"' not in page.text
    assert 'id="top-losers-rows"' not in page.text
    assert "function renderTopMovers()" not in script.text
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
    server_time_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    received_at = datetime.now(timezone.utc).isoformat()
    monkeypatch.setattr(main.binance_adapter, "get_server_time_ms", lambda: server_time_ms)
    calls = []
    candles = _research_test_candles(server_time_ms)
    monkeypatch.setattr(main.binance_adapter, "get_recent_trade", lambda symbol: {
        "exchange":"binance","symbol":symbol,"price":"159","live_verified":True,
        "data_status":"verified_recent_trade","source_timestamp":received_at,
        "received_at":received_at,"freshness":{"age_ms":1000}
    })
    def fake_klines(symbol, interval, limit, *, server_time_ms=None):
        calls.append(server_time_ms)
        return {
            "exchange":"binance","symbol":symbol,"timeframe":interval,"source":"test",
            "source_url":"https://example.invalid","received_at":received_at,
            "completion_time_reference":"exchange_server_time",
            "completion_time_timestamp":datetime.fromtimestamp(server_time_ms / 1000, timezone.utc).isoformat(),
            "timestamp_semantics":"test candle boundary","data_status":"timestamped_candles",
            "live_verified":False,"candles":candles[:limit]
        }
    monkeypatch.setattr(main.binance_adapter, "get_klines", fake_klines)
    response=client.get("/api/v1/research/summary/BTCUSDT?interval=1h&limit=60")
    assert response.status_code == 200
    body=response.json()
    assert body["schema_version"] == "1.0"
    assert body["market_observation"]["live_verified"] is True
    assert body["candle_window"]["live_verified"] is False
    assert body["candle_window"]["completion_time_reference"] == "exchange_server_time"
    assert body["candle_window"]["source_timestamp_semantics"] == "last_completed_candle_close_time_inclusive"
    assert body["candle_window"]["completion_time_timestamp"] == datetime.fromtimestamp(server_time_ms / 1000, timezone.utc).isoformat()
    assert body["candle_window"]["completed_candles"] == 59
    assert body["candle_window"]["freshness"]["status"] == "partial"
    assert calls == [server_time_ms]
    assert body["technical_analysis"]["trend"] == "bullish"

def test_ai_research_summary_keeps_candle_analysis_when_trade_feed_is_limited(monkeypatch):
    from app import main
    from app.exchanges.binance import ExchangeDataError
    server_time_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    received_at = datetime.now(timezone.utc).isoformat()
    monkeypatch.setattr(main.binance_adapter, "get_server_time_ms", lambda: server_time_ms)
    candles = _research_test_candles(server_time_ms)
    def limited(symbol):
        raise ExchangeDataError("rate limited", status_code=429, retry_after="5")
    monkeypatch.setattr(main.binance_adapter, "get_recent_trade", limited)
    monkeypatch.setattr(main.binance_adapter, "get_klines", lambda symbol, interval, limit, *, server_time_ms=None: {
        "exchange":"binance","symbol":symbol,"timeframe":interval,"source":"test",
        "source_url":"https://example.invalid","received_at":received_at,
        "completion_time_reference":"exchange_server_time",
        "completion_time_timestamp":datetime.fromtimestamp(server_time_ms / 1000, timezone.utc).isoformat(),
        "timestamp_semantics":"test candle boundary","data_status":"timestamped_candles",
        "live_verified":False,"candles":candles[:limit]
    })
    response=client.get("/api/v1/research/summary/BTCUSDT?interval=1h&limit=60")
    assert response.status_code == 200
    body=response.json()
    assert body["market_observation"] is None
    assert body["data_quality"]["recent_trade_live_verified"] is False
    assert body["data_quality"]["recent_trade_error"]["upstream_status"] == 429
    assert body["technical_analysis"]["sample_size"] == 59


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

@pytest.mark.parametrize(
    ("upstream_status", "expected_http_status"),
    [(403, 403), (418, 503), (429, 503), (451, 451)],
)
def test_research_summary_does_not_fallback_after_binance_access_restriction(
    monkeypatch, upstream_status, expected_http_status
):
    from app import main
    from app.exchanges.binance import ExchangeDataError

    def restricted_server_time():
        raise ExchangeDataError("Binance access restricted", status_code=upstream_status, retry_after="10")

    bybit_calls = []
    monkeypatch.setattr(main.binance_adapter, "get_server_time_ms", restricted_server_time)
    monkeypatch.setattr(main.bybit_adapter, "get_server_time_ms", lambda: pytest.fail("Bybit fallback must not run after Binance restriction"))
    monkeypatch.setattr(
        main.bybit_adapter, "get_klines",
        lambda symbol, interval, limit, category="spot": bybit_calls.append(symbol),
    )
    response = client.get("/api/v1/research/summary/ETHUSDT?interval=1h&limit=60")
    assert response.status_code == expected_http_status
    assert response.json()["detail"]["upstream_status"] == upstream_status
    assert response.headers.get("retry-after") == "10"
    assert bybit_calls == []


def test_research_summary_preserves_bybit_fallback_restrictions(monkeypatch):
    from app import main
    from app.exchanges.binance import ExchangeDataError

    server_time_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    monkeypatch.setattr(main.binance_adapter, "get_server_time_ms", lambda: server_time_ms)
    monkeypatch.setattr(main.bybit_adapter, "get_server_time_ms", lambda: server_time_ms)
    monkeypatch.setattr(
        main.binance_adapter, "get_klines",
        lambda symbol, interval, limit, *, server_time_ms=None: (
            _ for _ in ()
        ).throw(ExchangeDataError("Binance temporarily unavailable", status_code=503)),
    )

    bybit_calls = []
    def restricted_bybit(symbol, interval, limit, category="spot"):
        bybit_calls.append(symbol)
        raise ExchangeDataError("Bybit region restricted", status_code=451, retry_after="30")

    monkeypatch.setattr(main.bybit_adapter, "get_klines", restricted_bybit)
    response = client.get("/api/v1/research/summary/ETHUSDT?interval=1h&limit=60")
    assert response.status_code == 451
    detail = response.json()["detail"]
    assert detail["source"] == "bybit"
    assert detail["upstream_status"] == 451
    assert detail["retry_after"] == "30"
    assert detail["primary_source_error"]["source"] == "binance"
    assert detail["primary_source_error"]["upstream_status"] == 503
    assert response.headers["retry-after"] == "30"
    assert bybit_calls == ["ETHUSDT"]


def test_research_summary_uses_bybit_candles_without_mixing_binance_trade(monkeypatch):
    from app import main
    from app.exchanges.binance import ExchangeDataError

    local_now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    server_time_ms = (local_now_ms // 3_600_000) * 3_600_000 + 30_000
    received_at = datetime.now(timezone.utc).isoformat()
    monkeypatch.setattr(main.binance_adapter, "get_server_time_ms", lambda: local_now_ms)
    monkeypatch.setattr(main.bybit_adapter, "get_server_time_ms", lambda: server_time_ms)

    candles = _cache_test_candles(
        60, "1h", server_time_ms, close_time_inclusive=False
    )
    monkeypatch.setattr(
        main.binance_adapter, "get_recent_trade",
        lambda symbol: (_ for _ in ()).throw(
            ExchangeDataError("Binance trade unavailable", status_code=503)
        ),
    )
    monkeypatch.setattr(
        main.binance_adapter, "get_klines",
        lambda symbol, interval, limit, *, server_time_ms=None: (_ for _ in ()).throw(
            ExchangeDataError("Binance candles unavailable", status_code=503)
        ),
    )
    monkeypatch.setattr(main.bybit_adapter, "get_klines", lambda symbol, interval, limit, category="spot": {
        "exchange": "bybit", "symbol": symbol, "timeframe": interval,
        "source": "Bybit test", "source_url": "https://example.invalid/bybit",
        "received_at": received_at,
        "source_timestamp": datetime.fromtimestamp(server_time_ms / 1000, timezone.utc).isoformat(),
        "source_timestamp_ms": server_time_ms,
        "timestamp_semantics": "Bybit response server time and exclusive candle boundaries",
        "data_status": "timestamped_candles", "live_verified": False,
        "candles": candles[:limit],
    })
    response = client.get("/api/v1/research/summary/BTCUSDT?interval=1h&limit=50")
    assert response.status_code == 200
    body = response.json()
    assert body["request"]["exchange"] == "bybit"
    assert body["request"]["fallback_used"] is True
    assert body["market_observation"] is None
    assert body["candle_window"]["exchange"] == "bybit"
    assert body["candle_window"]["fallback"]["used"] is True
    assert body["candle_window"]["source_timestamp"] == candles[-2]["close_time"]
    assert body["candle_window"]["source_timestamp_semantics"] == "last_completed_candle_close_boundary_exclusive"
    assert body["candle_window"]["completion_time_reference"] == "bybit_response_server_time"
    assert body["candle_window"]["completed_candles"] == 59
    assert body["candle_window"]["freshness"]["status"] == "partial"
    assert body["data_quality"]["recent_trade_live_verified"] is False
    assert body["data_quality"]["status"] == "bybit_completed_candle_fallback"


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


def _cache_test_candles(limit=60, interval="1h", server_time_ms=None, *, close_time_inclusive=True):
    interval_ms = {"1h": 3_600_000, "4h": 14_400_000, "1d": 86_400_000}[interval]
    if server_time_ms is None:
        server_time_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    current_open_ms = (server_time_ms // interval_ms) * interval_ms
    first_open_ms = current_open_ms - (limit - 1) * interval_ms
    candles = []
    for index in range(limit):
        open_ms = first_open_ms + index * interval_ms
        close_ms = open_ms + interval_ms - (1 if close_time_inclusive else 0)
        close = 100 + index
        candles.append({
            "open": str(close - 0.5), "high": str(close + 1),
            "low": str(close - 1), "close": str(close), "volume": "10",
            "open_time": datetime.fromtimestamp(open_ms / 1000, timezone.utc).isoformat(),
            "close_time": datetime.fromtimestamp(close_ms / 1000, timezone.utc).isoformat(),
            "is_closed": close_ms < server_time_ms if close_time_inclusive else close_ms <= server_time_ms,
        })
    return candles


def _cache_test_market(symbol, interval, limit, server_time_ms=None, *, exchange="binance"):
    if server_time_ms is None:
        server_time_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    inclusive = exchange == "binance"
    received_at = datetime.now(timezone.utc).isoformat()
    return {
        "exchange": exchange, "symbol": symbol.upper(), "timeframe": interval,
        "source": f"test {exchange.title()} Spot candles", "source_url": f"https://example.invalid/{exchange}",
        "received_at": received_at,
        "source_timestamp": received_at,
        "timestamp_semantics": "test candle boundary",
        "data_status": "timestamped_candles", "live_verified": False,
        "candles": _cache_test_candles(
            limit, interval, server_time_ms, close_time_inclusive=inclusive
        ),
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
    clock_calls = []
    server_time_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    monkeypatch.setattr(
        main_module.binance_adapter, "get_server_time_ms",
        lambda: clock_calls.append(True) or server_time_ms,
    )

    def fake_klines(symbol, interval, limit, *, server_time_ms=None):
        candle_calls.append((symbol, interval, limit, server_time_ms))
        return _cache_test_market(symbol, interval, limit, server_time_ms)

    def fake_trade(symbol):
        trade_calls.append(symbol)
        return {
            "exchange": "binance", "symbol": symbol.upper(),
            "price": str(170 + len(trade_calls)), "live_verified": True,
            "data_status": "verified_recent_trade",
            "source_timestamp": datetime.now(timezone.utc).isoformat(),
            "received_at": datetime.now(timezone.utc).isoformat(),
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
    assert candle_calls[0][3] == server_time_ms
    assert len(clock_calls) == 2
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



def test_research_summary_rejects_stale_candle_cache_after_exchange_clock_advances(monkeypatch):
    from app import main as main_module
    from app.exchanges.binance import ExchangeDataError

    local_now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    first_clock = (local_now_ms // 3_600_000) * 3_600_000 + 30_000
    clock_values = iter([first_clock, first_clock + 3_600_000 + 16_000])
    clock_calls = []
    candle_calls = []
    monkeypatch.setattr(
        main_module.binance_adapter, "get_server_time_ms",
        lambda: clock_calls.append(True) or next(clock_values),
    )
    monkeypatch.setattr(
        main_module.binance_adapter, "get_recent_trade",
        lambda symbol: {
            "exchange": "binance", "symbol": symbol, "price": "100",
            "live_verified": True, "source_timestamp": datetime.now(timezone.utc).isoformat(),
        },
    )

    def fake_klines(symbol, interval, limit, *, server_time_ms=None):
        candle_calls.append(server_time_ms)
        return _cache_test_market(symbol, interval, limit, server_time_ms)

    monkeypatch.setattr(main_module.binance_adapter, "get_klines", fake_klines)

    def bybit_clock_unavailable():
        raise ExchangeDataError("Bybit clock unavailable", status_code=503)

    monkeypatch.setattr(main_module.bybit_adapter, "get_server_time_ms", bybit_clock_unavailable)

    first = client.get("/api/v1/research/summary/BTCUSDT?interval=1h&limit=60")
    second = client.get("/api/v1/research/summary/BTCUSDT?interval=1h&limit=60")

    assert first.status_code == 200
    assert second.status_code == 503
    assert len(clock_calls) == 2
    assert len(candle_calls) == 1
    assert "Neither Binance nor Bybit returned a valid" in second.json()["detail"]["error"]
