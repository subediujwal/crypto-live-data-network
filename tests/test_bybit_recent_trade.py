from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
import json
import threading
import time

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
    assert result["freshness"]["age_ms"] == result["source_age_ms"]
    assert result["freshness"]["max_age_ms"] == 30_000
    assert result["freshness"]["age_ms"] <= result["freshness"]["max_age_ms"]
    assert "recent-trade" in requested[0]


def test_bybit_recent_trade_rejects_missing_or_mismatched_symbol():
    for source_symbol in (None, "ETHUSDT"):
        row = {
            "execId": "trade-1", "price": "100", "size": "1",
            "side": "Buy", "time": str(int(datetime.now(timezone.utc).timestamp() * 1000)),
        }
        if source_symbol is not None:
            row["symbol"] = source_symbol
        payload = json.dumps({"retCode": 0, "result": {"list": [row]}}).encode()
        adapter = BybitAdapter(http_get=lambda url, timeout, body=payload: body)
        with pytest.raises(ExchangeDataError, match="omitted or mismatched"):
            adapter.get_recent_trade("BTCUSDT")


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
    }]}}, "mismatched the requested symbol"),
    ({"retCode": 0, "result": {"list": [{
        "execId": "trade-2", "symbol": "BTCUSDT", "price": "NaN",
        "size": "0.01", "time": "1700000000000",
    }]}}, "invalid recent-trade values"),
])
def test_bybit_recent_trade_rejects_invalid_or_mismatched_records(payload, expected):
    with pytest.raises(ExchangeDataError, match=expected):
        BybitAdapter(http_get=lambda url, timeout: json.dumps(payload).encode()).get_recent_trade("BTCUSDT")



def test_bybit_retcode_rate_limits_and_access_restrictions_are_preserved():
    payloads = [
        (10006, 429),
        (10018, 429),
        (10009, 403),
        (10010, 403),
        (10024, 403),
        (10016, 503),
    ]
    for ret_code, expected_status in payloads:
        payload = {
            "retCode": ret_code,
            "retMsg": f"provider failure {ret_code}",
            "result": {"list": []},
        }
        adapter = BybitAdapter(
            http_get=lambda url, timeout, body=json.dumps(payload).encode(): body
        )
        with pytest.raises(ExchangeDataError) as caught:
            adapter.get_klines("BTCUSDT", "1h", 100)
        assert caught.value.status_code == expected_status
        assert caught.value.response_detail == {
            "retCode": ret_code, "retMsg": f"provider failure {ret_code}",
        }


def test_bybit_http_error_statuses_preserve_provider_response_and_retry_after(monkeypatch):
    from io import BytesIO
    from urllib.error import HTTPError
    from app.exchanges import bybit as bybit_module

    for status in (403, 429, 451, 500, 503):
        body = json.dumps({"provider_status": status, "message": "upstream response"}).encode()

        def fail(request, timeout, status_code=status, response_body=body):
            raise HTTPError(
                request.full_url, status_code, "Provider response",
                {"Retry-After": "11"}, BytesIO(response_body),
            )

        monkeypatch.setattr(bybit_module, "urlopen", fail)
        with pytest.raises(ExchangeDataError) as caught:
            BybitAdapter().get_recent_trade("BTCUSDT")
        assert caught.value.status_code == status
        assert caught.value.retry_after == "11"
        assert caught.value.response_detail == {
            "provider_status": status, "message": "upstream response",
        }


def test_bybit_http_error_preserves_http_date_retry_after_and_shared_cooldown(monkeypatch):
    from io import BytesIO
    from urllib.error import HTTPError
    from app.exchanges import bybit as bybit_module

    retry_after = format_datetime(datetime.now(timezone.utc) + timedelta(seconds=90), usegmt=True)
    calls = []

    def blocked(request, timeout):
        calls.append(request.full_url)
        raise HTTPError(request.full_url, 418, "IP banned", {"Retry-After": retry_after}, BytesIO(b'{"message":"restricted"}'))

    monkeypatch.setattr(bybit_module, "urlopen", blocked)
    adapter = BybitAdapter()
    with pytest.raises(ExchangeDataError) as first:
        adapter.get_recent_trade("BTCUSDT")
    assert first.value.retry_after == retry_after
    with pytest.raises(ExchangeDataError) as second:
        adapter.get_klines("ETHUSDT", "1h", 10)
    assert second.value.status_code == 418
    assert int(second.value.retry_after) >= 1
    assert len(calls) == 1


def test_bybit_http_error_preserves_retry_after_and_upstream_body(monkeypatch):
    from io import BytesIO
    from urllib.error import HTTPError
    from app.exchanges import bybit as bybit_module

    body = b'{"retCode":10006,"retMsg":"Too many visits"}'

    def fail(request, timeout):
        raise HTTPError(
            request.full_url, 429, "Too Many Requests",
            {"Retry-After": "17"}, BytesIO(body),
        )

    monkeypatch.setattr(bybit_module, "urlopen", fail)
    with pytest.raises(ExchangeDataError) as caught:
        BybitAdapter().get_recent_trade("BTCUSDT")
    assert caught.value.status_code == 429
    assert caught.value.retry_after == "17"
    assert caught.value.response_detail == {"retCode": 10006, "retMsg": "Too many visits"}


def test_bybit_rate_limit_sets_shared_cooldown_across_endpoints():
    calls = []
    payload = {
        "retCode": 10006, "retMsg": "Too many visits",
        "result": {"list": []},
    }
    adapter = BybitAdapter(
        http_get=lambda url, timeout: calls.append(url) or json.dumps(payload).encode(),
    )
    with pytest.raises(ExchangeDataError) as first:
        adapter.get_recent_trade("BTCUSDT")
    assert first.value.status_code == 429
    assert int(first.value.retry_after) >= 1

    with pytest.raises(ExchangeDataError) as second:
        adapter.get_klines("BTCUSDT", "1h", 100)
    assert second.value.status_code == 429
    assert int(second.value.retry_after) >= 1
    assert "cooldown" in str(second.value).lower()
    assert len(calls) == 1


def test_bybit_retry_after_longer_than_one_day_is_not_truncated():
    assert BybitAdapter._retry_delay("172800", 429) == 172800

def test_request_lock_contention_expires_within_bybit_request_deadline():
    calls = []
    adapter = BybitAdapter(
        http_get=lambda url, timeout: calls.append((url, timeout)) or b'{}',
        timeout_seconds=0.03,
    )
    assert adapter._request_lock.acquire(blocking=False)
    started = time.monotonic()
    try:
        with pytest.raises(ExchangeDataError) as caught:
            adapter.get_recent_trade("BTCUSDT")
    finally:
        adapter._request_lock.release()

    assert time.monotonic() - started < 0.5
    assert caught.value.status_code == 503
    assert caught.value.retry_after == "1"
    assert caught.value.response_detail["failure_class"] == "request_queue_timeout"
    assert calls == []


def test_bybit_http_timeout_includes_time_spent_waiting_for_request_slot():
    observed_timeouts = []
    adapter = BybitAdapter(
        http_get=lambda url, timeout: observed_timeouts.append(timeout) or b'{}',
        timeout_seconds=0.4,
    )
    assert adapter._request_lock.acquire(blocking=False)
    release = threading.Timer(0.05, adapter._request_lock.release)
    release.start()
    try:
        assert adapter._request_bytes("https://example.invalid/test", 0.4) == b'{}'
    finally:
        release.join(timeout=1)

    assert len(observed_timeouts) == 1
    assert 0.1 < observed_timeouts[0] < 0.39


def test_bybit_418_without_retry_after_uses_maximum_conservative_cooldown():
    assert BybitAdapter._retry_delay(None, 418) == 259_200
