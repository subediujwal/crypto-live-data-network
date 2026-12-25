from datetime import datetime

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
        b'["1700002800000","101","103","100","102","12","1200"],'
        b'["1699999200000","100","102","99","101","10","1000"]'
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
        b'["1700002800000","101","103","100","102","12","1200"],'
        b'["1699999200000","100","102","99","101","10","1000"]'
        b']}}'
    )
    result = BybitAdapter(http_get=lambda url, timeout: payload).get_klines("BTCUSDT", "1h")
    by_start = {candle["open_time_ms"] if "open_time_ms" in candle else int(datetime.fromisoformat(candle["open_time"]).timestamp() * 1000): candle for candle in result["candles"]}
    assert by_start[1699999200000]["is_closed"] is True
    assert by_start[1700002800000]["is_closed"] is False
    assert result["source_age_ms"] >= 0


def test_bybit_klines_require_exchange_server_time_for_candle_finality():
    from app.exchanges.binance import ExchangeDataError

    payload = b'{"retCode":0,"result":{"list":[["1699999200000","100","102","99","101","10","1000"]]}}'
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

    bad = b'{"retCode":0,"time":1700002800000,"result":{"list":[["1699999200000","100","90","99","101","10","1000"]]}}'
    adapter = BybitAdapter(http_get=lambda url, timeout: bad)
    try:
        adapter.get_klines("BTCUSDT", "1h")
    except ExchangeDataError as exc:
        assert "invalid or inconsistent" in str(exc)
    else:
        raise AssertionError("Expected inconsistent OHLC data to be rejected")



def test_bybit_server_time_uses_exchange_milliseconds_and_short_cache():
    payload = b'{"retCode":0,"time":1700007200000,"result":{"timeSecond":"1700007200"}}'
    calls = []
    adapter = BybitAdapter(http_get=lambda url, timeout: calls.append(url) or payload)

    assert adapter.get_server_time_ms() == 1700007200000
    assert adapter.get_server_time_ms() == 1700007200000
    assert len(calls) == 1
    assert "/v5/market/time" in calls[0]


def test_bybit_server_time_rejects_boolean_and_fractional_timestamps():
    from app.exchanges.binance import ExchangeDataError

    for payload in (
        b'{"retCode":0,"time":true,"result":{}}',
        b'{"retCode":0,"time":1700007200000.5,"result":{}}',
    ):
        adapter = BybitAdapter(http_get=lambda url, timeout, body=payload: body)
        try:
            adapter.get_server_time_ms()
        except ExchangeDataError:
            pass
        else:
            raise AssertionError("Expected malformed Bybit server time to be rejected")


def test_bybit_klines_reject_boolean_and_fractional_open_timestamps():
    from app.exchanges.binance import ExchangeDataError

    for start in (b"true", b"1700002800000.5"):
        payload = (
            b'{"retCode":0,"time":1700007200000,"result":{"list":[['
            + start
            + b',"100","102","99","101","10","1000"]]}}'
        )
        adapter = BybitAdapter(http_get=lambda url, timeout, body=payload: body)
        try:
            adapter.get_klines("BTCUSDT", "1h")
        except ExchangeDataError as exc:
            assert "timestamp" in str(exc)
        else:
            raise AssertionError("Expected malformed Bybit kline timestamp to be rejected")
