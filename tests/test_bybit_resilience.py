import json

import pytest

from app.exchanges.binance import ExchangeDataError
from app.exchanges.bybit import BybitAdapter


@pytest.mark.parametrize("status, expected_wait", [(403, "600"), (429, "60")])
def test_refusal_pauses_every_bybit_endpoint(status, expected_wait):
    calls = []

    def refuse(url, timeout):
        calls.append(url)
        raise ExchangeDataError("refused", status_code=status)

    adapter = BybitAdapter(http_get=refuse)
    with pytest.raises(ExchangeDataError) as first:
        adapter.get_ticker("BTCUSDT")
    with pytest.raises(ExchangeDataError) as second:
        adapter.get_klines("BTCUSDT", "1h")

    assert first.value.retry_after == expected_wait
    assert second.value.status_code == status
    assert len(calls) == 1


def test_server_error_does_not_start_a_pause():
    calls = []

    def fail(url, timeout):
        calls.append(url)
        raise ExchangeDataError("boom", status_code=500)

    adapter = BybitAdapter(http_get=fail)
    for _ in range(2):
        with pytest.raises(ExchangeDataError):
            adapter.get_ticker("BTCUSDT")
    assert len(calls) == 2


@pytest.mark.parametrize("result", [None, [], {"list": [None]}])
def test_malformed_ticker_is_a_source_error(result):
    body = json.dumps({"retCode": 0, "result": result}).encode()
    adapter = BybitAdapter(http_get=lambda url, timeout: body)
    with pytest.raises(ExchangeDataError):
        adapter.get_ticker("BTCUSDT")
