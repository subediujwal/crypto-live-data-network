import http.client
import json

import pytest

from app.exchanges.binance import ExchangeDataError
from app.exchanges.bybit import BybitAdapter
from app.exchanges.coingecko import CoinGeckoAdapter, CoinGeckoDataError
from app.exchanges.kraken import KrakenAdapter


def test_bybit_invalid_nested_response_is_a_structured_error():
    adapter = BybitAdapter(http_get=lambda url, timeout: b'{"retCode":0,"result":null}')
    with pytest.raises(ExchangeDataError, match="no ticker"):
        adapter.get_ticker("BTCUSDT")


def test_bybit_non_object_ticker_row_is_a_structured_error():
    payload = {"retCode": 0, "result": {"list": ["bad-row"]}}
    adapter = BybitAdapter(http_get=lambda url, timeout: json.dumps(payload).encode())
    with pytest.raises(ExchangeDataError, match="no ticker"):
        adapter.get_ticker("BTCUSDT")


@pytest.mark.parametrize(
    "adapter,invoke",
    [
        (BybitAdapter, lambda adapter: adapter.get_ticker("BTCUSDT")),
        (KrakenAdapter, lambda adapter: adapter.get_ticker("XBTUSD")),
    ],
)
def test_exchange_adapters_normalize_interrupted_http_reads(adapter, invoke):
    def interrupted(url, timeout):
        raise http.client.IncompleteRead(b'{"partial":', 20)
    with pytest.raises(ExchangeDataError, match="interrupted"):
        invoke(adapter(http_get=interrupted))


def test_coingecko_normalizes_interrupted_http_reads():
    def interrupted(url, timeout):
        raise http.client.IncompleteRead(b'[{"id":', 20)
    adapter = CoinGeckoAdapter(http_get=interrupted, api_key="test-key")
    with pytest.raises(CoinGeckoDataError, match="interrupted"):
        adapter._json("/coins/list")
