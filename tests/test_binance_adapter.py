import json
from datetime import datetime, timezone
from http.client import IncompleteRead

import pytest

from app.exchanges import binance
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
    assert result["completion_time_reference"] == "local_receipt_time"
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


def test_get_klines_rejects_malformed_rows():
    adapter = BinanceSpotAdapter(http_get=fake_response([[1, "bad"]]))
    with pytest.raises(ExchangeDataError):
        adapter.get_klines("BTCUSDT", "1m", 10)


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


@pytest.mark.parametrize("event_time", [True, 10 ** 100])
def test_recent_trade_rejects_boolean_or_out_of_range_event_timestamps(event_time):
    adapter = BinanceSpotAdapter(http_get=fake_response([
        {"id": 123, "price": "67000.25", "qty": "0.01", "time": event_time}
    ]))
    with pytest.raises(ExchangeDataError):
        adapter.get_recent_trade("BTCUSDT")


def test_get_server_time_ms_is_cached_briefly():
    calls = []

    def http_get(url, timeout):
        calls.append(url)
        return json.dumps({"serverTime": 1_700_000_000_000}).encode("utf-8")

    adapter = BinanceSpotAdapter(http_get=http_get)
    assert adapter.get_server_time_ms() == 1_700_000_000_000
    assert adapter.get_server_time_ms() == 1_700_000_000_000
    assert len(calls) == 1
    assert calls[0].endswith("/api/v3/time")


def test_get_server_time_ms_rejects_invalid_response():
    adapter = BinanceSpotAdapter(http_get=fake_response({"serverTime": True}))
    with pytest.raises(ExchangeDataError):
        adapter.get_server_time_ms()


def test_get_klines_uses_exchange_server_time_when_provided():
    adapter = BinanceSpotAdapter(http_get=fake_response([sample_kline(close_ms=1999)]))
    result = adapter.get_klines("BTCUSDT", "1m", 10, server_time_ms=1500)
    assert result["completion_time_reference"] == "exchange_server_time"
    assert result["completion_time_timestamp"].startswith("1970-01-01T00:00:01")
    assert result["candles"][0]["is_closed"] is False


def test_get_klines_honors_per_call_timeout_override():
    observed = []

    def http_get(url, timeout):
        observed.append(timeout)
        return json.dumps([sample_kline()]).encode("utf-8")

    adapter = BinanceSpotAdapter(http_get=http_get, timeout_seconds=5.0)
    adapter.get_klines("BTCUSDT", "1m", 10, timeout_seconds=0.25)
    assert len(observed) == 1
    assert 0 < observed[0] <= 0.25


def test_http451_access_restriction_pauses_all_binance_endpoints():
    calls = []

    def restricted(url, timeout):
        calls.append(url)
        raise ExchangeDataError("region restricted", status_code=451)

    adapter = BinanceSpotAdapter(http_get=restricted)
    with pytest.raises(ExchangeDataError) as first:
        adapter.get_server_time_ms()
    assert first.value.status_code == 451
    assert first.value.retry_after == "300"

    with pytest.raises(ExchangeDataError) as second:
        adapter.get_klines("BTCUSDT", "1h", 100)
    assert second.value.status_code == 451
    assert len(calls) == 1


@pytest.mark.parametrize("index,value", [
    (0, float("inf")), (6, 10**20), (8, "many"), (8, None), (8, -1),
])
def test_malformed_kline_fields_raise_source_error_not_client_error(index, value):
    row = sample_kline()
    row[index] = value
    adapter = BinanceSpotAdapter(http_get=fake_response([row]))
    with pytest.raises(ExchangeDataError):
        adapter.get_klines("BTCUSDT", "1h")


@pytest.mark.parametrize("error", [ConnectionResetError(), IncompleteRead(b"")])
def test_broken_response_read_raises_source_error(monkeypatch, error):
    def broken(*args, **kwargs):
        raise error

    monkeypatch.setattr(binance, "urlopen", broken)
    with pytest.raises(ExchangeDataError):
        BinanceSpotAdapter().get_server_time_ms()


def test_request_gate_wait_is_bounded_by_per_call_timeout():
    calls = []
    adapter = BinanceSpotAdapter(http_get=lambda url, timeout: calls.append((url, timeout)) or fake_response([sample_kline()])(url, timeout))
    adapter._request_lock.acquire()
    try:
        with pytest.raises(ExchangeDataError, match="deadline"):
            adapter.get_klines("BTCUSDT", "1m", 10, timeout_seconds=0.01)
    finally:
        adapter._request_lock.release()
    assert calls == []


def test_recent_trade_honors_timeout_override():
    now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    observed = []

    def http_get(url, timeout):
        observed.append(timeout)
        return json.dumps([{
            "id": 123, "price": "67000.25", "qty": "0.01", "time": now_ms,
        }]).encode()

    adapter = BinanceSpotAdapter(http_get=http_get, timeout_seconds=5.0)
    adapter.get_recent_trade("BTCUSDT", timeout_seconds=0.25)
    assert len(observed) == 1
    assert 0 < observed[0] <= 0.25


def test_server_time_cache_lock_wait_is_bounded_by_timeout():
    import time
    from app.exchanges.binance import BinanceSpotAdapter, ExchangeDataError

    adapter = BinanceSpotAdapter(http_get=lambda url, timeout: pytest.fail("HTTP must not run while cache lock is held"))
    adapter._server_time_cache_lock.acquire()
    started = time.monotonic()
    try:
        with pytest.raises(ExchangeDataError, match="server-time cache wait exceeded"):
            adapter.get_server_time_ms(timeout_seconds=0.01)
    finally:
        adapter._server_time_cache_lock.release()
    assert time.monotonic() - started < 0.25
