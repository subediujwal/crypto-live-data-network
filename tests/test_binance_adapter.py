import json
import threading
import time
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from io import BytesIO
from urllib.error import HTTPError

import pytest

from app.exchanges.binance import BinanceSpotAdapter, ExchangeDataError


def fake_response(payload):
    return lambda url, timeout: json.dumps(payload).encode("utf-8")


def sample_kline(open_ms=60_000, close_ms=119_999):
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
        http_get=fake_response([sample_kline(120_000, 179_999), sample_kline(60_000, 119_999)])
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
    assert first.value.retry_after == "259200"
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
    adapter = BinanceSpotAdapter(http_get=fake_response([sample_kline()]))
    result = adapter.get_klines("BTCUSDT", "1m", 10, server_time_ms=90_000)
    assert result["completion_time_reference"] == "exchange_server_time"
    assert result["completion_time_timestamp"].startswith("1970-01-01T00:01:30")
    assert result["candles"][0]["is_closed"] is False


def test_get_klines_honors_per_call_timeout_override():
    observed = []

    def http_get(url, timeout):
        observed.append(timeout)
        return json.dumps([sample_kline()]).encode("utf-8")

    adapter = BinanceSpotAdapter(http_get=http_get, timeout_seconds=5.0)
    adapter.get_klines("BTCUSDT", "1m", 10, timeout_seconds=0.25)
    assert observed == [pytest.approx(0.25, abs=0.005)]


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



def test_get_klines_rejects_missing_interval_between_candles():
    rows = [
        sample_kline(60_000, 119_999),
        sample_kline(180_000, 239_999),
    ]
    with pytest.raises(ExchangeDataError, match="missing or discontinuous"):
        BinanceSpotAdapter(http_get=fake_response(rows)).get_klines("BTCUSDT", "1m", 10)


def test_get_klines_rejects_inconsistent_ohlc_and_negative_trade_count():
    invalid_ohlc = sample_kline()
    invalid_ohlc[2] = "101"
    with pytest.raises(ExchangeDataError, match="OHLC values are inconsistent"):
        BinanceSpotAdapter(http_get=fake_response([invalid_ohlc])).get_klines("BTCUSDT", "1m", 10)

    invalid_trade_count = sample_kline()
    invalid_trade_count[8] = -1
    with pytest.raises(ExchangeDataError, match="trade count is invalid"):
        BinanceSpotAdapter(http_get=fake_response([invalid_trade_count])).get_klines("BTCUSDT", "1m", 10)


def test_default_http_error_preserves_bounded_upstream_body_and_retry_after(monkeypatch):
    from app.exchanges import binance as binance_module

    body = b'{"code":-1003,"msg":"Too many requests"}'

    def fail(request, timeout):
        raise HTTPError(
            request.full_url, 503, "Service Unavailable",
            {"Retry-After": "9"}, BytesIO(body),
        )

    monkeypatch.setattr(binance_module, "urlopen", fail)
    with pytest.raises(ExchangeDataError) as caught:
        BinanceSpotAdapter().get_price("BTCUSDT")
    assert caught.value.status_code == 503
    assert caught.value.retry_after == "9"
    assert caught.value.response_detail == {"code": -1003, "msg": "Too many requests"}

def test_default_http_error_preserves_http_date_retry_after_and_shared_cooldown(monkeypatch):
    from app.exchanges import binance as binance_module

    retry_after = format_datetime(datetime.now(timezone.utc) + timedelta(seconds=90), usegmt=True)
    calls = []

    def blocked(request, timeout):
        calls.append(request.full_url)
        raise HTTPError(request.full_url, 418, "IP banned", {"Retry-After": retry_after}, BytesIO(b'{"code":-1003}'))

    monkeypatch.setattr(binance_module, "urlopen", blocked)
    adapter = BinanceSpotAdapter()
    with pytest.raises(ExchangeDataError) as first:
        adapter.get_price("BTCUSDT")
    assert first.value.retry_after == retry_after
    with pytest.raises(ExchangeDataError) as second:
        adapter.get_klines("ETHUSDT", "1h", 10)
    assert second.value.status_code == 418
    assert int(second.value.retry_after) >= 1
    assert len(calls) == 1


def test_default_http_error_preserves_retry_after_for_regional_restriction(monkeypatch):
    from app.exchanges import binance as binance_module

    def blocked(request, timeout):
        raise HTTPError(
            request.full_url, 451, "Unavailable For Legal Reasons",
            {"Retry-After": "123"}, BytesIO(b'{"message":"restricted"}'),
        )

    monkeypatch.setattr(binance_module, "urlopen", blocked)
    adapter = BinanceSpotAdapter()
    with pytest.raises(ExchangeDataError) as caught:
        adapter.get_price("BTCUSDT")
    assert caught.value.status_code == 451
    assert caught.value.retry_after == "123"


def test_binance_retry_after_longer_than_one_day_is_not_truncated():
    assert BinanceSpotAdapter._retry_delay("172800", 429) == 172800

def test_request_lock_contention_expires_within_binance_request_deadline():
    calls = []
    adapter = BinanceSpotAdapter(
        http_get=lambda url, timeout: calls.append((url, timeout)) or b'{}',
        timeout_seconds=0.03,
    )
    assert adapter._request_lock.acquire(blocking=False)
    started = time.monotonic()
    try:
        with pytest.raises(ExchangeDataError) as caught:
            adapter.get_price("BTCUSDT")
    finally:
        adapter._request_lock.release()

    assert time.monotonic() - started < 0.5
    assert caught.value.status_code == 503
    assert caught.value.retry_after == "1"
    assert caught.value.response_detail["failure_class"] == "request_queue_timeout"
    assert calls == []


def test_binance_http_timeout_includes_time_spent_waiting_for_request_slot():
    observed_timeouts = []
    adapter = BinanceSpotAdapter(
        http_get=lambda url, timeout: observed_timeouts.append(timeout) or b'{}',
        timeout_seconds=0.4,
    )
    assert adapter._request_lock.acquire(blocking=False)
    release = threading.Timer(0.05, adapter._request_lock.release)
    release.start()
    try:
        assert adapter._get_json("https://example.invalid/test") == {}
    finally:
        release.join(timeout=1)

    assert len(observed_timeouts) == 1
    assert 0.1 < observed_timeouts[0] < 0.39



def test_default_http_error_preserves_full_plain_text_body_and_marks_oversized_body(monkeypatch):
    from app.exchanges import binance as binance_module

    body = b"x" * 4096

    def blocked(request, timeout):
        raise HTTPError(
            request.full_url, 418, "IP banned",
            {"Retry-After": "120"}, BytesIO(body),
        )

    monkeypatch.setattr(binance_module, "urlopen", blocked)
    with pytest.raises(ExchangeDataError) as caught:
        BinanceSpotAdapter().get_price("BTCUSDT")
    assert caught.value.status_code == 418
    assert caught.value.retry_after == "120"
    assert caught.value.response_detail == {"response_excerpt": "x" * 4096}

    oversized = b"y" * 70_000
    monkeypatch.setattr(
        binance_module, "urlopen",
        lambda request, timeout: (_ for _ in ()).throw(
            HTTPError(request.full_url, 418, "IP banned", {"Retry-After": "120"}, BytesIO(oversized))
        ),
    )
    with pytest.raises(ExchangeDataError) as large:
        BinanceSpotAdapter().get_price("BTCUSDT")
    assert large.value.response_detail["body_truncated"] is True
    assert large.value.response_detail["body_limit_bytes"] == 65_536
    assert len(large.value.response_detail["response_body"]) == 65_536


@pytest.mark.parametrize(
    ("status_code", "expected_retry_after"),
    [(418, "259200"), (451, "300")],
)
def test_restriction_without_retry_after_reports_applied_cooldown(
    monkeypatch, status_code, expected_retry_after
):
    from app.exchanges import binance as binance_module

    calls = []

    def blocked(request, timeout):
        calls.append(request.full_url)
        raise HTTPError(
            request.full_url,
            status_code,
            "Provider restriction",
            {},
            BytesIO(b'{"message":"restricted"}'),
        )

    monkeypatch.setattr(binance_module, "urlopen", blocked)
    adapter = BinanceSpotAdapter()

    with pytest.raises(ExchangeDataError) as first:
        adapter.get_price("BTCUSDT")
    assert first.value.status_code == status_code
    assert first.value.retry_after == expected_retry_after

    # The shared cooldown must stop another endpoint without a second HTTP call.
    with pytest.raises(ExchangeDataError) as second:
        adapter.get_klines("BTCUSDT", "1h", 10)
    assert second.value.status_code == status_code
    assert int(second.value.retry_after) >= 1
    assert len(calls) == 1
