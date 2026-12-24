import json
import http.client

import pytest

from app.exchanges.binance import BinanceSpotAdapter, ExchangeDataError


def fake_response(payload):
    return lambda url, timeout: json.dumps(payload).encode("utf-8")


def sample_kline(open_ms=1000, close_ms=1999):
    return [
        open_ms, "100.0", "110.0", "90.0", "105.0", "12.5",
        close_ms, "1300.0", 42, "6.0", "630.0", "0",
    ]


def test_get_price_preserves_exchange_source_and_does_not_claim_verified_live():
    adapter = BinanceSpotAdapter(
        http_get=fake_response({"symbol": "BTCUSDT", "price": "67234.12000000"})
    )
    result = adapter.get_price("btcusdt")
    assert result["exchange"] == "binance"
    assert result["symbol"] == "BTCUSDT"
    assert result["price"] == "67234.12000000"
    assert result["source"] == "Binance Spot public REST API"
    assert result["source_timestamp"] is None
    assert result["data_status"] == "unverified"
    assert result["live_verified"] is False
    assert result["fallback"] is None


def test_invalid_symbol_is_rejected_before_network_request():
    def should_not_run(url, timeout):
        raise AssertionError("Network must not be called for invalid symbols")
    adapter = BinanceSpotAdapter(http_get=should_not_run)
    with pytest.raises(ValueError):
        adapter.get_price("BTC/USDT")


def test_response_symbol_must_match_request():
    adapter = BinanceSpotAdapter(
        http_get=fake_response({"symbol": "ETHUSDT", "price": "3000"})
    )
    with pytest.raises(ExchangeDataError):
        adapter.get_price("BTCUSDT")


@pytest.mark.parametrize("price", ["0", "-1", "NaN", "Infinity", "not-a-price"])
def test_invalid_prices_are_rejected(price):
    adapter = BinanceSpotAdapter(
        http_get=fake_response({"symbol": "BTCUSDT", "price": price})
    )
    with pytest.raises(ExchangeDataError):
        adapter.get_price("BTCUSDT")


def test_rate_limit_error_is_propagated_without_retry_storm():
    def rate_limited(url, timeout):
        raise ExchangeDataError(
            "Binance rate limit or IP restriction response.",
            status_code=429,
            retry_after="2",
        )
    adapter = BinanceSpotAdapter(http_get=rate_limited)
    with pytest.raises(ExchangeDataError) as error:
        adapter.get_price("BTCUSDT")
    assert error.value.status_code == 429
    assert error.value.retry_after == "2"


def test_get_klines_normalizes_ohlcv_and_candle_boundary_timestamps():
    adapter = BinanceSpotAdapter(http_get=fake_response([sample_kline()]))
    result = adapter.get_klines("btcusdt", "1m", 10)
    candle = result["candles"][0]
    assert result["exchange"] == "binance"
    assert result["symbol"] == "BTCUSDT"
    assert result["timeframe"] == "1m"
    assert result["live_verified"] is False
    assert "candle boundaries" in result["timestamp_semantics"]
    assert candle["open"] == "100.0"
    assert candle["high"] == "110.0"
    assert candle["low"] == "90.0"
    assert candle["close"] == "105.0"
    assert candle["volume"] == "12.5"
    assert candle["quote_volume"] == "1300.0"
    assert candle["trade_count"] == 42
    assert candle["is_closed"] is True


@pytest.mark.parametrize(
    ("symbol", "interval", "limit"),
    [
        ("BTC/USDT", "1m", 10),
        ("BTCUSDT", "2x", 10),
        ("BTCUSDT", "1m", 0),
        ("BTCUSDT", "1m", 501),
    ],
)
def test_get_klines_rejects_invalid_parameters(symbol, interval, limit):
    def should_not_run(url, timeout):
        raise AssertionError("Network must not be called for invalid parameters")
    adapter = BinanceSpotAdapter(http_get=should_not_run)
    with pytest.raises(ValueError):
        adapter.get_klines(symbol, interval, limit)


def test_get_klines_accepts_historical_start_and_end_window():
    urls = []
    def http_get(url, timeout):
        urls.append(url)
        return json.dumps([sample_kline()]).encode()
    BinanceSpotAdapter(http_get=http_get).get_klines(
        "BTCUSDT", "1h", 80, start_time_ms=1700000000000, end_time_ms=1701000000000
    )
    assert "startTime=1700000000000" in urls[0]
    assert "endTime=1701000000000" in urls[0]


@pytest.mark.parametrize(
    "start_time_ms,end_time_ms",
    [(-1, None), (None, -1), (1700000000000, 1700000000000), (1700000000001, 1700000000000)],
)
def test_get_klines_rejects_invalid_historical_window(start_time_ms, end_time_ms):
    def should_not_run(url, timeout):
        raise AssertionError("Network must not be called for invalid historical windows")
    with pytest.raises(ValueError):
        BinanceSpotAdapter(http_get=should_not_run).get_klines(
            "BTCUSDT", "1h", 80, start_time_ms=start_time_ms, end_time_ms=end_time_ms
        )


def test_get_klines_rejects_malformed_rows():
    adapter = BinanceSpotAdapter(http_get=fake_response([[1, "bad"]]))
    with pytest.raises(ExchangeDataError):
        adapter.get_klines("BTCUSDT", "1m", 10)

def test_interrupted_binance_response_is_normalized():
    def interrupted(url, timeout):
        raise http.client.IncompleteRead(b'{"symbol":"BTCUSDT"', 10)
    with pytest.raises(ExchangeDataError, match="interrupted"):
        BinanceSpotAdapter(http_get=interrupted).get_price("BTCUSDT")


def test_get_klines_rejects_invalid_trade_count_metadata():
    row = sample_kline()
    row[8] = "not-an-integer"
    with pytest.raises(ExchangeDataError, match="trade-count metadata"):
        BinanceSpotAdapter(http_get=fake_response([row])).get_klines("BTCUSDT", "1m", 10)


def test_get_klines_rejects_non_chronological_rows():
    adapter = BinanceSpotAdapter(
        http_get=fake_response([sample_kline(2000, 2999), sample_kline(1000, 1999)])
    )
    with pytest.raises(ExchangeDataError):
        adapter.get_klines("BTCUSDT", "1m", 10)

from datetime import datetime, timezone


def test_recent_trade_uses_exchange_event_timestamp_for_freshness():
    now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    adapter = BinanceSpotAdapter(http_get=fake_response([
        {"id": 123, "price": "67000.25", "qty": "0.01", "time": now_ms,
         "isBuyerMaker": False, "isBestMatch": True}
    ]))
    result = adapter.get_recent_trade("BTCUSDT")
    assert result["exchange"] == "binance"
    assert result["price"] == "67000.25"
    assert result["live_verified"] is True
    assert result["data_status"] == "verified_recent_trade"
    assert result["freshness"]["age_ms"] <= 30000


def test_recent_trade_marks_old_event_stale():
    adapter = BinanceSpotAdapter(http_get=fake_response([
        {"id": 123, "price": "67000.25", "qty": "0.01", "time": 1000}
    ]))
    result = adapter.get_recent_trade("BTCUSDT")
    assert result["live_verified"] is False
    assert result["data_status"] == "stale_trade"

def test_24h_stats_preserve_window_volume_and_unverified_status():
    payload={
        "symbol":"BTCUSDT","priceChange":"250.00","priceChangePercent":"0.35",
        "weightedAvgPrice":"67000","prevClosePrice":"67000","lastPrice":"67250",
        "openPrice":"67000","highPrice":"68000","lowPrice":"66000",
        "volume":"123.45","quoteVolume":"8270000","openTime":1700000000000,
        "closeTime":1700086399999,"count":9876
    }
    result=BinanceSpotAdapter(http_get=fake_response(payload)).get_24h_stats("BTCUSDT")
    assert result["price_change_percent"] == "0.35"
    assert result["base_volume"] == "123.45"
    assert result["quote_volume"] == "8270000"
    assert result["trade_count"] == 9876
    assert result["live_verified"] is False
    assert result["source_timestamp"] is None


def test_24h_stats_reject_invalid_window_metadata():
    payload={"symbol":"BTCUSDT","priceChange":"1","priceChangePercent":"1",
        "weightedAvgPrice":"1","openPrice":"1","highPrice":"2","lowPrice":"1",
        "lastPrice":"1","volume":"1","quoteVolume":"1","openTime":2000,
        "closeTime":1000,"count":1}
    with pytest.raises(ExchangeDataError):
        BinanceSpotAdapter(http_get=fake_response(payload)).get_24h_stats("BTCUSDT")


def test_rate_limit_cooldown_is_shared_across_all_binance_endpoints():
    calls = []
    def rate_limited(url, timeout):
        calls.append(url)
        raise ExchangeDataError("rate limited", status_code=429, retry_after="30")
    adapter = BinanceSpotAdapter(http_get=rate_limited)
    with pytest.raises(ExchangeDataError) as first:
        adapter.get_recent_trade("BTCUSDT")
    assert first.value.status_code == 429
    assert first.value.retry_after == "30"
    # A different endpoint must be blocked locally without another upstream hit.
    with pytest.raises(ExchangeDataError) as second:
        adapter.get_24h_stats("ETHUSDT")
    assert second.value.status_code == 429
    assert int(second.value.retry_after) > 0
    assert len(calls) == 1


def test_rate_limit_without_retry_after_uses_conservative_cooldown():
    calls = []
    def rate_limited(url, timeout):
        calls.append(url)
        raise ExchangeDataError("IP restricted", status_code=418)
    adapter = BinanceSpotAdapter(http_get=rate_limited)
    with pytest.raises(ExchangeDataError) as first:
        adapter.get_price("BTCUSDT")
    assert first.value.retry_after == "120"
    with pytest.raises(ExchangeDataError) as second:
        adapter.get_klines("BTCUSDT", "1m", 10)
    assert second.value.status_code == 418
    assert len(calls) == 1


def test_top_usdt_scan_universe_ranks_volume_and_excludes_stablecoins_and_leveraged_tokens():
    payload = [
        {"symbol":"BTCUSDT","quoteVolume":"1000"},
        {"symbol":"ETHUSDT","quoteVolume":"800"},
        {"symbol":"DOGEUSDT","quoteVolume":"100"},
        {"symbol":"USDCUSDT","quoteVolume":"9999"},
        {"symbol":"BTCUPUSDT","quoteVolume":"9000"},
        {"symbol":"BTCUSD","quoteVolume":"5000"},
        {"symbol":"BADUSDT","quoteVolume":"NaN"},
    ]
    urls=[]
    def http_get(url, timeout):
        urls.append(url)
        return json.dumps(payload).encode()
    result=BinanceSpotAdapter(http_get=http_get).get_top_usdt_symbols(limit=2)
    assert result["symbols"] == ["BTCUSDT", "ETHUSDT"]
    assert result["limit"] == 2
    assert "ticker/24hr" in urls[0]


def test_top_usdt_scan_limit_is_bounded():
    with pytest.raises(ValueError):
        BinanceSpotAdapter(http_get=lambda url, timeout: b"[]").get_top_usdt_symbols(limit=51)


def test_stablecoin_monitor_reports_exchange_local_deviation_vs_usdt():
    from datetime import datetime, timezone
    now=int(datetime.now(timezone.utc).timestamp()*1000)
    payload=[
        {"symbol":"USDCUSDT","lastPrice":"0.999","quoteVolume":"1000000","closeTime":now,
         "priceChangePercent":"-0.1","highPrice":"1.001","lowPrice":"0.998"},
        {"symbol":"FDUSDUSDT","lastPrice":"1.012","quoteVolume":"500000","closeTime":now,
         "priceChangePercent":"1.2","highPrice":"1.02","lowPrice":"0.999"},
        {"symbol":"BTCUSDT","lastPrice":"90000","quoteVolume":"9999999","closeTime":now},
    ]
    adapter=BinanceSpotAdapter(http_get=lambda url,timeout:json.dumps(payload).encode())
    result=adapter.get_stablecoin_monitor()
    assert result["record_count"] == 2
    assert result["records"][0]["symbol"] == "FDUSDUSDT"
    assert result["records"][0]["status"] == "large_deviation_over_100bps"
    assert result["records"][1]["peg_deviation_bps_vs_usdt"] == pytest.approx(-10.0)
    assert result["records"][1]["live_verified"] is True
    assert result["global_supply_included"] is False
    assert "not a direct USD oracle" in result["reference_semantics"]


def test_stablecoin_monitor_does_not_mark_old_ticker_as_live():
    from datetime import datetime, timezone, timedelta
    old=int((datetime.now(timezone.utc)-timedelta(minutes=5)).timestamp()*1000)
    payload=[{"symbol":"USDCUSDT","lastPrice":"1.001","quoteVolume":"100","closeTime":old}]
    adapter=BinanceSpotAdapter(http_get=lambda url,timeout:json.dumps(payload).encode())
    result=adapter.get_stablecoin_monitor()
    assert result["records"][0]["live_verified"] is False
    assert result["records"][0]["data_status"] == "stale_24h_ticker"
