from datetime import datetime, timezone
import pytest

from app.analysis.binance_futures_scanner import BinanceFuturesSignalScanner


class FakeAdapter:
    source = "Binance USD-M Futures public REST API"
    def __init__(self, payloads):
        self.payloads = payloads
        self.calls = []
    def _get_json(self, path, params=None):
        self.calls.append((path, params or {}))
        key = (path, (params or {}).get("symbol"), (params or {}).get("interval"))
        if key in self.payloads:
            return self.payloads[key], "https://fapi.binance.com" + path
        if path in self.payloads:
            return self.payloads[path], "https://fapi.binance.com" + path
        raise RuntimeError("unexpected endpoint " + path)


def test_discovery_filters_contract_type_quote_status_and_duplicates():
    markets = {"symbols": [
        {"symbol":"BTCUSDT","baseAsset":"BTC","quoteAsset":"USDT","contractType":"PERPETUAL","status":"TRADING"},
        {"symbol":"ETHUSDT","baseAsset":"ETH","quoteAsset":"USDT","contractType":"CURRENT_QUARTER","status":"TRADING"},
        {"symbol":"BTCBUSD","baseAsset":"BTC","quoteAsset":"BUSD","contractType":"PERPETUAL","status":"TRADING"},
        {"symbol":"OLDUSDT","baseAsset":"OLD","quoteAsset":"USDT","contractType":"PERPETUAL","status":"BREAK"},
        {"symbol":"DUPUSDT","baseAsset":"DUP","quoteAsset":"USDT","contractType":"PERPETUAL","status":"TRADING"},
        {"symbol":"DUPUSDT","baseAsset":"DUP","quoteAsset":"USDT","contractType":"PERPETUAL","status":"TRADING"},
    ]}
    tickers = [
        {"symbol":"BTCUSDT","quoteVolume":"200","lastPrice":"100","closeTime":1},
        {"symbol":"DUPUSDT","quoteVolume":"100","lastPrice":"10","closeTime":1},
    ]
    eligible, dup_markets, _ = BinanceFuturesSignalScanner._discover(markets, tickers)
    assert [row["symbol"] for row in eligible] == ["BTCUSDT"]
    assert dup_markets == 1


def test_discovery_ranks_by_quote_volume_and_rejects_bad_ticker_rows():
    markets = {"symbols":[
        {"symbol":"ETHUSDT","baseAsset":"ETH","quoteAsset":"USDT","contractType":"PERPETUAL","status":"TRADING"},
        {"symbol":"BTCUSDT","baseAsset":"BTC","quoteAsset":"USDT","contractType":"PERPETUAL","status":"TRADING"},
    ]}
    tickers = [
        {"symbol":"ETHUSDT","quoteVolume":"20","lastPrice":"2"},
        {"symbol":"BTCUSDT","quoteVolume":"100","lastPrice":"10"},
        {"symbol":"BADUSDT","quoteVolume":"NaN","lastPrice":"1"},
    ]
    rows, _, _ = BinanceFuturesSignalScanner._discover(markets, tickers)
    assert [row["symbol"] for row in rows] == ["BTCUSDT","ETHUSDT"]


def test_scan_limit_validation():
    scanner = BinanceFuturesSignalScanner(FakeAdapter({}))
    for invalid in (0, 101, True, 1.5):
        with pytest.raises(ValueError):
            scanner.scan(invalid)


def test_candle_validation_accepts_completed_contiguous_history_and_rejects_bad_rows():
    interval = 900_000
    now = (1_800_000_000_000 // interval) * interval
    received = datetime.fromtimestamp(now / 1000, timezone.utc)
    def rows():
        base = now - 200 * interval
        return [[base+i*interval, "10", "12", "9", "11", "100", base+(i+1)*interval-1, "1000", 10, "50", "500", "0"] for i in range(200)]
    candles, age = BinanceFuturesSignalScanner._validate_candles(rows(), symbol="BTCUSDT", timeframe="15m", server_time_ms=now, received_at=received)
    assert len(candles) == 200
    assert 0 <= age <= interval
    duplicate = rows()
    duplicate[-1] = duplicate[-2]
    with pytest.raises(ValueError):
        BinanceFuturesSignalScanner._validate_candles(duplicate, symbol="BTCUSDT", timeframe="15m", server_time_ms=now, received_at=received)
    malformed = rows()
    malformed[5][2] = "8"
    with pytest.raises(ValueError):
        BinanceFuturesSignalScanner._validate_candles(malformed, symbol="BTCUSDT", timeframe="15m", server_time_ms=now, received_at=received)


def test_signal_requires_all_three_timeframes_and_relative_volume():
    complete = {"analysis":{"direction":"bullish","trend_direction":"bullish","momentum_direction":"bullish","relative_volume":1.2}}
    rows = {frame:{"status":"complete",**complete} for frame in ("15m","1h","4h")}
    assert BinanceFuturesSignalScanner._signal(rows)["direction"] == "BUY"
    rows["4h"] = {"status":"unavailable"}
    assert BinanceFuturesSignalScanner._signal(rows)["direction"] == "INSUFFICIENT_DATA"
    rows["4h"] = {"status":"complete","analysis":{"direction":"bearish","trend_direction":"bearish","momentum_direction":"bearish","relative_volume":2}}
    assert BinanceFuturesSignalScanner._signal(rows)["direction"] == "WAIT"
    rows["4h"] = {"status":"complete","analysis":{"direction":"bullish","trend_direction":"bullish","momentum_direction":"bullish","relative_volume":0.2}}
    assert BinanceFuturesSignalScanner._signal(rows)["direction"] == "WAIT"


def test_malformed_metadata_and_duplicate_tickers_fail_closed():
    with pytest.raises(ValueError):
        BinanceFuturesSignalScanner._discover({"symbols":None}, [])
    markets = {"symbols":[{"symbol":"BTCUSDT","baseAsset":"BTC","quoteAsset":"USDT","contractType":"PERPETUAL","status":"TRADING"}]}
    tickers = [{"symbol":"BTCUSDT","quoteVolume":"10","lastPrice":"1"}] * 3
    rows, _, duplicates = BinanceFuturesSignalScanner._discover(markets, tickers)
    assert rows == []
    assert duplicates == 1


def test_ticker_timestamp_must_be_recent_when_server_time_is_supplied():
    markets = {"symbols":[{"symbol":"BTCUSDT","baseAsset":"BTC","quoteAsset":"USDT","contractType":"PERPETUAL","status":"TRADING"}]}
    tickers = [{"symbol":"BTCUSDT","quoteVolume":"10","lastPrice":"1","closeTime":1}]
    rows, _, _ = BinanceFuturesSignalScanner._discover(markets, tickers, server_time_ms=1_800_000_000_000)
    assert rows == []
