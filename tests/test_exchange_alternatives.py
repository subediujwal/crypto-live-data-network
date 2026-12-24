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
