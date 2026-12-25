from datetime import datetime, timezone
import json

import pytest

from app.exchanges.binance import ExchangeDataError
from app.exchanges.bybit import BybitAdapter


def test_bybit_recent_trade_preserves_execution_time_and_verifies_freshness():
    requested = []
    event_ms = int(datetime.now(timezone.utc).timestamp() * 1000) - 1000
    payload = json.dumps({
        "retCode": 0,
        "result": {"list": [{
            "execId": "bybit-trade-1", "symbol": "BTCUSDT",
            "price": "65000.25", "size": "0.01", "side": "Buy",
            "time": str(event_ms),
        }]},
    }).encode()
    adapter = BybitAdapter(http_get=lambda url, timeout: requested.append(url) or payload)

    result = adapter.get_recent_trade("btcusdt", max_age_seconds=30)

    assert result["price"] == "65000.25"
    assert result["size"] == "0.01"
    assert result["trade_id"] == "bybit-trade-1"
    assert result["side"] == "Buy"
    assert result["data_status"] == "verified_recent_trade"
    assert result["live_verified"] is True
    assert result["source_timestamp"]
    assert result["received_at"]
    assert "recent-trade" in requested[0]


def test_bybit_recent_trade_marks_old_execution_event_stale():
    event_ms = int(datetime.now(timezone.utc).timestamp() * 1000) - 60_000
    payload = json.dumps({
        "retCode": 0,
        "result": {"list": [{
            "execId": "old-trade", "symbol": "BTCUSDT",
            "price": "65000", "size": "0.01", "side": "Sell",
            "time": str(event_ms),
        }]},
    }).encode()

    result = BybitAdapter(http_get=lambda url, timeout: payload).get_recent_trade("BTCUSDT", 30)

    assert result["data_status"] == "stale_recent_trade"
    assert result["live_verified"] is False


@pytest.mark.parametrize("payload,expected", [
    ({"retCode": 0, "result": {"list": [{
        "execId": "trade-1", "symbol": "ETHUSDT", "price": "65000",
        "size": "0.01", "time": "1700000000000",
    }]}}, "did not match"),
    ({"retCode": 0, "result": {"list": [{
        "execId": "trade-2", "symbol": "BTCUSDT", "price": "NaN",
        "size": "0.01", "time": "1700000000000",
    }]}}, "invalid recent-trade values"),
])
def test_bybit_recent_trade_rejects_invalid_or_mismatched_records(payload, expected):
    with pytest.raises(ExchangeDataError, match=expected):
        BybitAdapter(http_get=lambda url, timeout: json.dumps(payload).encode()).get_recent_trade("BTCUSDT")


def test_bybit_rate_limit_cooldown_is_shared_across_endpoints():
    calls = []

    def rate_limited(url, timeout):
        calls.append(url)
        raise ExchangeDataError("Bybit rate limited", status_code=429, retry_after="30")

    adapter = BybitAdapter(http_get=rate_limited)
    with pytest.raises(ExchangeDataError) as first:
        adapter.get_recent_trade("BTCUSDT")
    assert first.value.status_code == 429
    assert first.value.retry_after == "30"

    with pytest.raises(ExchangeDataError) as second:
        adapter.get_klines("BTCUSDT", "1h", 100)
    assert second.value.status_code == 429
    assert int(second.value.retry_after) > 0
    assert len(calls) == 1


def test_bybit_request_gate_respects_remaining_deadline():
    calls = []
    adapter = BybitAdapter(http_get=lambda url, timeout: calls.append(url) or b"{}")
    adapter._request_lock.acquire()
    try:
        with pytest.raises(ExchangeDataError, match="deadline"):
            adapter.get_klines("BTCUSDT", "1h", 100, timeout_seconds=0.01)
    finally:
        adapter._request_lock.release()
    assert calls == []


def test_bybit_api_level_rate_limit_code_starts_shared_cooldown():
    calls = []

    def api_limited(url, timeout):
        calls.append(url)
        return json.dumps({"retCode": 10006, "retMsg": "Too many visits"}).encode()

    adapter = BybitAdapter(http_get=api_limited)
    with pytest.raises(ExchangeDataError) as first:
        adapter.get_recent_trade("BTCUSDT")
    assert first.value.status_code == 429
    assert first.value.retry_after == "60"

    with pytest.raises(ExchangeDataError) as second:
        adapter.get_klines("BTCUSDT", "1h", 100)
    assert second.value.status_code == 429
    assert len(calls) == 1
