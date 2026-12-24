import json
import http.client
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

from datetime import datetime, timezone


def test_recent_trade_uses_newest_event_timestamp_and_freshness():
    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    payload = {"trades":[
        {"trade_id":"older","product_id":"BTC-USD","price":"65000","size":"0.1","time":"2020-01-01T00:00:00Z"},
        {"trade_id":"newest","product_id":"BTC-USD","price":"67000","size":"0.01","time":now},
    ],"best_bid":"66999","best_ask":"67001"}
    adapter=CoinbaseAdapter(http_get=response(payload))
    result=adapter.get_recent_trade("BTC-USD")
    assert result["trade_id"] == "newest"
    assert result["live_verified"] is True
    assert result["data_status"] == "verified_recent_trade"


def test_recent_trade_marks_old_event_stale():
    payload={"trades":[{"trade_id":"old","product_id":"BTC-USD","price":"100","size":"1","time":"2020-01-01T00:00:00Z"}]}
    result=CoinbaseAdapter(http_get=response(payload)).get_recent_trade("BTC-USD")
    assert result["live_verified"] is False

def test_coinbase_candles_are_normalized_to_chronological_order():
    newer={"start":"1700000060","low":"90","high":"110","open":"100","close":"105","volume":"12"}
    older={"start":"1700000000","low":"90","high":"110","open":"100","close":"105","volume":"12"}
    adapter=CoinbaseAdapter(http_get=response({"candles":[newer,older]}))
    result=adapter.get_candles("BTC-USD","ONE_MINUTE",1700000000,1700000120)
    assert result["candles"][0]["open_time"] < result["candles"][1]["open_time"]


def test_interrupted_coinbase_response_is_normalized():
    def interrupted(url, timeout):
        raise http.client.IncompleteRead(b'{"candles":[', 10)
    adapter = CoinbaseAdapter(http_get=interrupted)
    with pytest.raises(ExchangeDataError, match="interrupted"):
        adapter.get_candles("BTC-USD", "ONE_MINUTE", 1700000000, 1700000600)
