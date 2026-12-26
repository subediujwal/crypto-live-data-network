import json
import time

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
    assert observed == [0.25]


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


def test_get_spot_universe_snapshot_fetches_two_bounded_sources_and_caches():
    calls = []

    def http_get(url, timeout):
        calls.append(url)
        if url.endswith("/api/v3/exchangeInfo"):
            return json.dumps({"symbols": [{
                "symbol": "BTCUSDT", "baseAsset": "BTC", "quoteAsset": "USDT",
                "status": "TRADING", "isSpotTradingAllowed": True,
            }]}).encode()
        if url.endswith("/api/v3/ticker/24hr"):
            return json.dumps([{
                "symbol": "BTCUSDT", "lastPrice": "90000",
                "quoteVolume": "250000000", "priceChangePercent": "1.2",
            }]).encode()
        raise AssertionError(f"Unexpected Binance endpoint: {url}")

    adapter = BinanceSpotAdapter(http_get=http_get)
    first = adapter.get_spot_universe_snapshot()

    assert len(calls) == 2
    assert first["exchange"] == "binance"
    assert first["request_count"] == 2
    assert first["data_status"] == "exchange_ticker_snapshot_unverified"
    assert first["live_verified"] is False
    assert first["markets"][0]["symbol"] == "BTCUSDT"
    assert first["tickers"][0]["quoteVolume"] == "250000000"

    second = adapter.get_spot_universe_snapshot()
    assert len(calls) == 2
    assert second["cache_status"] == "cached"


@pytest.mark.parametrize(
    ("exchange_info", "tickers", "message"),
    [
        ({"symbols": []}, [], "market catalogue"),
        ({"symbols": [{"symbol": "BTCUSDT"}]}, {}, "ticker snapshot"),
    ],
)
def test_get_spot_universe_snapshot_rejects_invalid_bulk_payloads(exchange_info, tickers, message):
    calls = []

    def http_get(url, timeout):
        calls.append(url)
        if url.endswith("/api/v3/exchangeInfo"):
            return json.dumps(exchange_info).encode()
        return json.dumps(tickers).encode()

    adapter = BinanceSpotAdapter(http_get=http_get)
    with pytest.raises(ExchangeDataError, match=message):
        adapter.get_spot_universe_snapshot()


def test_get_server_time_ms_force_refresh_bypasses_short_cache():
    calls = []
    values = iter([1_700_000_000_000, 1_700_000_000_123])

    def http_get(url, timeout):
        calls.append(url)
        return json.dumps({"serverTime": next(values)}).encode("utf-8")

    adapter = BinanceSpotAdapter(http_get=http_get)
    assert adapter.get_server_time_ms() == 1_700_000_000_000
    assert adapter.get_server_time_ms() == 1_700_000_000_000
    assert adapter.get_server_time_ms(force_refresh=True) == 1_700_000_000_123
    assert len(calls) == 2


def test_binance_rest_requests_are_spaced_to_avoid_bursts(monkeypatch):
    clock = {"now": 100.0}
    request_times = []

    def monotonic():
        return clock["now"]

    def sleep(seconds):
        clock["now"] += seconds

    def http_get(url, timeout):
        request_times.append(clock["now"])
        return json.dumps({"symbol": "BTCUSDT", "price": "90000"}).encode()

    monkeypatch.setattr("app.exchanges.binance.time.monotonic", monotonic)
    monkeypatch.setattr("app.exchanges.binance.time.sleep", sleep)
    adapter = BinanceSpotAdapter(
        http_get=http_get,
        min_request_interval_seconds=0.15,
    )

    adapter.get_price("BTCUSDT")
    adapter.get_price("BTCUSDT")
    adapter.get_price("BTCUSDT")

    assert request_times == pytest.approx([100.0, 100.15, 100.30])


def test_binance_request_pacing_can_be_disabled_for_deterministic_adapters():
    calls = []
    def http_get(url, timeout):
        calls.append(url)
        return json.dumps({"symbol": "BTCUSDT", "price": "90000"}).encode()

    adapter = BinanceSpotAdapter(
        http_get=http_get,
        min_request_interval_seconds=0,
    )
    adapter.get_price("BTCUSDT")
    adapter.get_price("BTCUSDT")
    assert len(calls) == 2


def test_spot_rate_limit_cooldown_is_persisted_and_reloaded():
    class CooldownStore:
        def __init__(self):
            self.state = None

        def get_provider_cooldown(self, provider):
            assert provider == "binance"
            return self.state

        def set_provider_cooldown(self, provider, cooldown_until_ms, status_code, reason):
            assert provider == "binance"
            self.state = {
                "provider": provider,
                "cooldown_until_ms": cooldown_until_ms,
                "status_code": status_code,
                "reason": reason,
            }

    store = CooldownStore()
    calls = []

    def blocked_http_get(url, timeout):
        calls.append(url)
        raise ExchangeDataError(
            "Binance temporary IP restriction",
            status_code=418,
            retry_after="120",
        )

    first = BinanceSpotAdapter(http_get=blocked_http_get)
    first.configure_cooldown_store(store)
    with pytest.raises(ExchangeDataError) as initial:
        first.get_price("BTCUSDT")
    assert initial.value.status_code == 418
    assert store.state is not None
    assert store.state["cooldown_until_ms"] > int(time.time() * 1000)

    second = BinanceSpotAdapter(
        http_get=lambda url, timeout: pytest.fail("must not contact Binance during persisted cooldown")
    )
    second.configure_cooldown_store(store)
    with pytest.raises(ExchangeDataError) as paused:
        second.get_price("BTCUSDT")
    assert paused.value.status_code == 418
    assert int(paused.value.retry_after) > 0
    assert len(calls) == 1


def test_spot_rate_limit_store_failure_fails_closed():
    class BrokenStore:
        def get_provider_cooldown(self, provider):
            raise RuntimeError("database unavailable")

    calls = []
    adapter = BinanceSpotAdapter(
        http_get=lambda url, timeout: calls.append(url) or b'{"symbol":"BTCUSDT","price":"1"}'
    )
    adapter.configure_cooldown_store(BrokenStore())
    with pytest.raises(ExchangeDataError, match="cooldown state is unavailable") as error:
        adapter.get_price("BTCUSDT")
    assert error.value.status_code == 503
    assert calls == []
