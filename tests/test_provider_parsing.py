import json
from http.client import IncompleteRead

import pytest

from app.exchanges import bybit
from app.exchanges.binance import BinanceSpotAdapter, ExchangeDataError, strict_int
from app.exchanges.bybit import BybitAdapter


def client(cls, payload):
    return cls(http_get=lambda url, timeout: json.dumps(payload).encode())


@pytest.mark.parametrize("value", [1.0, 1.5, "1.5", "1e3", "-1", " 1", "", True, None, "\u00b2"])
def test_strict_int_never_truncates(value):
    with pytest.raises(ValueError):
        strict_int(value)


def binance_row(**changes):
    row = [1000, "100", "110", "90", "105", "1", 1999, "100", 4, "1", "100", "0"]
    for index, value in changes.items():
        row[int(index[1:])] = value
    return row


@pytest.mark.parametrize("changes", [
    {"f0": 1000.9}, {"f6": 1999.5}, {"f8": 4.7},
    {"f2": "104"},   # high below close
    {"f2": "99"},    # high below open
    {"f3": "101"},   # low above open
    {"f1": "108", "f3": "106"},  # low above close
    {"f2": "80"},    # high below low
])
def test_binance_rejects_fractional_fields_and_inconsistent_ohlc(changes):
    with pytest.raises(ExchangeDataError):
        client(BinanceSpotAdapter, [binance_row(**changes)]).get_klines("BTCUSDT", "1h")


def test_binance_accepts_flat_candle():
    row = binance_row(f1="100", f2="100", f3="100", f4="100")
    assert client(BinanceSpotAdapter, [row]).get_klines("BTCUSDT", "1h")["candles"]


def test_binance_rejects_fractional_server_and_trade_times():
    with pytest.raises(ExchangeDataError):
        client(BinanceSpotAdapter, {"serverTime": 1700000000000.5}).get_server_time_ms()
    for field in ("time", "id"):
        trade = {"time": 1700000000000, "id": 1, "price": "1", "qty": "1", field: 1.5}
        with pytest.raises(ExchangeDataError):
            client(BinanceSpotAdapter, [trade]).get_recent_trade("BTCUSDT")


TICKER = {"symbol": "BTCUSDT", "lastPrice": "1", "price24hPcnt": "0", "volume24h": "1", "turnover24h": "1"}


@pytest.mark.parametrize("payload", [
    [], None, {"retCode": False, "result": {"list": [TICKER]}},
    {"retCode": 0}, {"retCode": 0, "result": []}, {"retCode": 0, "result": {"list": [None]}},
    {"retCode": 0, "result": {"list": [{**TICKER, "lastPrice": "0"}]}},
])
def test_bybit_ticker_rejects_malformed_responses(payload):
    with pytest.raises(ExchangeDataError):
        client(BybitAdapter, payload).get_ticker("BTCUSDT")


TRADE = {"symbol": "BTCUSDT", "time": "1700000000000", "price": "1", "size": "1", "execId": "a"}


@pytest.mark.parametrize("change", [
    {"symbol": None}, {"execId": None}, {"execId": 5}, {"execId": " "},
    {"time": "1700000000000.5"}, {"time": 1700000000000.5},
])
def test_bybit_trade_rejects_malformed_records(change):
    with pytest.raises(ExchangeDataError):
        client(BybitAdapter, {"retCode": 0, "result": {"list": [{**TRADE, **change}]}}).get_recent_trade("BTCUSDT")


ROW = ["1700000000000", "100", "110", "90", "105", "1", "100"]


def klines(row=ROW, time=1700003600000, **result):
    return {"retCode": 0, "time": time, "result": {"list": [row], **result}}


@pytest.mark.parametrize("payload", [
    klines(row=[1700000000000.5] + ROW[1:]), klines(row=["99999999999999999999"] + ROW[1:]),
    klines(time=1700003600000.5), klines(symbol="ETHUSDT"), klines(category="linear"),
    klines(row=ROW[:6]), klines(row=ROW[:2] + ["104"] + ROW[3:]),
])
def test_bybit_klines_reject_malformed_responses(payload):
    with pytest.raises(ExchangeDataError):
        client(BybitAdapter, payload).get_klines("BTCUSDT", "1h")


@pytest.mark.parametrize("error", [ConnectionResetError(), IncompleteRead(b"")])
def test_bybit_broken_read_raises_source_error(monkeypatch, error):
    def broken(*args, **kwargs):
        raise error

    monkeypatch.setattr(bybit, "urlopen", broken)
    with pytest.raises(ExchangeDataError):
        BybitAdapter().get_ticker("BTCUSDT")


@pytest.mark.parametrize("price", ["1e-400", "1e400"])
def test_binance_rejects_prices_that_cannot_be_used_as_floats(price):
    row = binance_row(f1=price, f2=price, f3=price, f4=price)
    with pytest.raises(ExchangeDataError):
        client(BinanceSpotAdapter, [row]).get_klines("BTCUSDT", "1h")
