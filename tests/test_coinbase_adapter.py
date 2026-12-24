import json
import pytest

from app.exchanges.binance import ExchangeDataError
from app.exchanges.coinbase import CoinbaseAdapter


def response(payload):
    return lambda url, timeout: json.dumps(payload).encode()


def test_coinbase_candles_preserve_venue_and_bucket_timestamp_semantics():
    adapter = CoinbaseAdapter(http_get=response({"candles":[
        {"start":"1700000000","low":"90","high":"110","open":"100","close":"105","volume":"12.5"}
    ]}))
    result = adapter.get_candles("btc-usd","ONE_MINUTE",1700000000,1700000600)
    assert result["exchange"] == "coinbase"
    assert result["symbol"] == "BTC-USD"
    assert result["live_verified"] is False
    assert "bucket opening time" in result["timestamp_semantics"]
    assert result["candles"][0]["close"] == "105"
    assert result["candles"][0]["volume"] == "12.5"


@pytest.mark.parametrize("args", [
    ("BTC/USD","ONE_MINUTE",1,61),
    ("BTC-USD","BAD",1,61),
    ("BTC-USD","ONE_MINUTE",61,1),
    ("BTC-USD","ONE_MINUTE",1,21001),
])
def test_invalid_coinbase_request_is_rejected_before_network(args):
    adapter = CoinbaseAdapter(http_get=lambda *a: (_ for _ in ()).throw(AssertionError("network called")))
    with pytest.raises(ValueError):
        adapter.get_candles(*args)


def test_coinbase_rejects_malformed_values():
    adapter = CoinbaseAdapter(http_get=response({"candles":[
        {"start":"1700000000","low":"NaN","high":"110","open":"100","close":"105","volume":"12"}
    ]}))
    with pytest.raises(ExchangeDataError):
        adapter.get_candles("BTC-USD","ONE_MINUTE",1700000000,1700000600)


def test_coinbase_rejects_duplicate_or_non_chronological_timestamps():
    candle={"start":"1700000000","low":"90","high":"110","open":"100","close":"105","volume":"12"}
    adapter=CoinbaseAdapter(http_get=response({"candles":[candle,candle]}))
    with pytest.raises(ExchangeDataError):
        adapter.get_candles("BTC-USD","ONE_MINUTE",1700000000,1700000600)
