from datetime import datetime, timezone
import json

from app.exchanges.bybit import BybitAdapter
from app.exchanges.kraken import KrakenAdapter


def test_bybit_public_ticker_normalizes_source_and_fields():
    payload = b'{"retCode":0,"result":{"list":[{"symbol":"BTCUSDT","lastPrice":"65000","price24hPcnt":"-0.02","volume24h":"100","turnover24h":"6500000"}]}}'
    adapter = BybitAdapter(http_get=lambda url, timeout: payload)
    result = adapter.get_ticker("btcusdt")
    assert result["exchange"] == "bybit"
    assert result["last_price"] == "65000"
    assert result["live_verified"] is False
    assert result["category"] == "spot"
    assert float(result["price_change_pct"]) == -2.0


def test_kraken_public_ticker_normalizes_exchange_native_pair():
    payload = b'{"error":[],"result":{"XXBTZUSD":{"c":["65000","0.1"],"o":"64000","v":["1","2"],"b":["64999","1","1"],"a":["65001","1","1"]}}}'
    adapter = KrakenAdapter(http_get=lambda url, timeout: payload)
    result = adapter.get_ticker("XBTUSD")
    assert result["exchange"] == "kraken"
    assert result["symbol"] == "XBTUSD"
    assert result["last_price"] == "65000"
    assert result["live_verified"] is False
    assert float(result["price_change_pct"]) > 1
    assert result["change_basis"] == "since_utc_daily_open"


def test_bybit_public_klines_normalize_and_sort_venue_native_candles():
    from app.exchanges.binance import ExchangeDataError

    payload = (
        b'{"retCode":0,"time":1700007200000,"result":{"list":['
        b'["1700003600000","101","103","100","102","12","1200"],'
        b'["1700000000000","100","102","99","101","10","1000"]'
        b']}}'
    )
    requested = []
    adapter = BybitAdapter(http_get=lambda url, timeout: (requested.append(url) or payload))
    result = adapter.get_klines("btcusdt", "1h", limit=50)
    assert result["exchange"] == "bybit"
    assert result["symbol"] == "BTCUSDT"
    assert result["timeframe"] == "1h"
    assert result["data_status"] == "timestamped_candles"
    assert result["live_verified"] is False
    assert len(result["candles"]) == 2
    assert result["candles"][0]["open"] == "100"
    assert result["candles"][0]["quote_volume"] == "1000"
    assert result["candles"][0]["open_time"] < result["candles"][1]["open_time"]
    assert result["source_timestamp_ms"] == 1700007200000
    assert all(candle["is_closed"] for candle in result["candles"])
    assert "interval=60" in requested[0]
    assert "category=spot" in requested[0]

def test_bybit_kline_finality_uses_exchange_server_time_not_local_receipt_time():
    payload = (
        b'{"retCode":0,"time":1700005400000,"result":{"list":['
        b'["1700003600000","101","103","100","102","12","1200"],'
        b'["1700000000000","100","102","99","101","10","1000"]'
        b']}}'
    )
    result = BybitAdapter(http_get=lambda url, timeout: payload).get_klines("BTCUSDT", "1h")
    by_start = {candle["open_time_ms"] if "open_time_ms" in candle else int(datetime.fromisoformat(candle["open_time"]).timestamp() * 1000): candle for candle in result["candles"]}
    assert by_start[1700000000000]["is_closed"] is True
    assert by_start[1700003600000]["is_closed"] is False
    assert result["source_age_ms"] >= 0


def test_bybit_klines_require_exchange_server_time_for_candle_finality():
    from app.exchanges.binance import ExchangeDataError

    payload = b'{"retCode":0,"result":{"list":[["1700000000000","100","102","99","101","10","1000"]]}}'
    adapter = BybitAdapter(http_get=lambda url, timeout: payload)
    try:
        adapter.get_klines("BTCUSDT", "1h")
    except ExchangeDataError as exc:
        assert "server timestamp" in str(exc)
    else:
        raise AssertionError("Expected Bybit candles without server time to be rejected")


def test_bybit_klines_reject_unsuccessful_or_inconsistent_provider_data():
    from app.exchanges.binance import ExchangeDataError

    adapter = BybitAdapter(http_get=lambda url, timeout: b'{"retCode":10001,"retMsg":"invalid symbol"}')
    try:
        adapter.get_klines("BTCUSDT", "1h")
    except ExchangeDataError as exc:
        assert "unsuccessful kline response" in str(exc)
    else:
        raise AssertionError("Expected Bybit error response to be rejected")

    bad = b'{"retCode":0,"time":1700003600000,"result":{"list":[["1700000000000","100","90","99","101","10","1000"]]}}'
    adapter = BybitAdapter(http_get=lambda url, timeout: bad)
    try:
        adapter.get_klines("BTCUSDT", "1h")
    except ExchangeDataError as exc:
        assert "invalid or inconsistent" in str(exc)
    else:
        raise AssertionError("Expected inconsistent OHLC data to be rejected")



def test_bybit_recent_trade_preserves_execution_time_and_verifies_freshness():
    event_ms = int(datetime.now(timezone.utc).timestamp() * 1000) - 1000
    payload = json.dumps({
        "retCode": 0,
        "result": {"list": [{
            "execId": "bybit-trade-1", "symbol": "BTCUSDT",
            "price": "65000.25", "size": "0.01", "side": "Buy",
            "time": str(event_ms),
        }]},
    }).encode()
    requested = []
    adapter = BybitAdapter(http_get=lambda url, timeout: requested.append(url) or payload)

    result = adapter.get_recent_trade("btcusdt", max_age_seconds=30)

    assert result["exchange"] == "bybit"
    assert result["symbol"] == "BTCUSDT"
    assert result["price"] == "65000.25"
    assert result["size"] == "0.01"
    assert result["trade_id"] == "bybit-trade-1"
    assert result["side"] == "Buy"
    assert result["data_status"] == "verified_recent_trade"
    assert result["live_verified"] is True
    assert result["source_timestamp"]
    assert result["received_at"]
    assert "recent-trade" in requested[0]
    assert "category=spot" in requested[0]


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


def test_bybit_recent_trade_rejects_invalid_or_mismatched_records():
    from app.exchanges.binance import ExchangeDataError

    wrong_symbol = json.dumps({
        "retCode": 0,
        "result": {"list": [{
            "execId": "trade-1", "symbol": "ETHUSDT",
            "price": "65000", "size": "0.01", "time": "1700000000000",
        }]},
    }).encode()
    try:
        BybitAdapter(http_get=lambda url, timeout: wrong_symbol).get_recent_trade("BTCUSDT")
    except ExchangeDataError as exc:
        assert "did not match" in str(exc)
    else:
        raise AssertionError("Expected mismatched Bybit trade symbol to be rejected")

    invalid_values = json.dumps({
        "retCode": 0,
        "result": {"list": [{
            "execId": "trade-2", "symbol": "BTCUSDT",
            "price": "NaN", "size": "0.01", "time": "1700000000000",
        }]},
    }).encode()
    try:
        BybitAdapter(http_get=lambda url, timeout: invalid_values).get_recent_trade("BTCUSDT")
    except ExchangeDataError as exc:
        assert "invalid recent-trade values" in str(exc)
    else:
        raise AssertionError("Expected invalid Bybit trade values to be rejected")
