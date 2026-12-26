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
    out_of_order = rows()
    out_of_order[10], out_of_order[11] = out_of_order[11], out_of_order[10]
    with pytest.raises(ValueError, match="out of order"):
        BinanceFuturesSignalScanner._validate_candles(out_of_order, symbol="BTCUSDT", timeframe="15m", server_time_ms=now, received_at=received)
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
    rows = {frame:{"status":"complete","analysis":{"direction":"bullish","trend_direction":"bullish","momentum_direction":"bullish","relative_volume":0.9}} for frame in ("15m","1h","4h")}
    assert BinanceFuturesSignalScanner._signal(rows)["direction"] == "WAIT"
    rows["4h"] = {"status":"complete","analysis":{"direction":"bullish","trend_direction":"bullish","momentum_direction":"bullish","relative_volume":0.2}}
    assert BinanceFuturesSignalScanner._signal(rows)["direction"] == "WAIT"
    rows["4h"] = {"status":"complete","analysis":{"direction":"bullish","trend_direction":"bullish","momentum_direction":"bullish","relative_volume":1.2,"conflicting_indicators":["Bearish range breakout conflicts with bullish EMA trend."]}}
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


def test_full_scan_uses_metadata_and_three_completed_timeframes_without_enrichment():
    from datetime import timedelta
    from urllib.parse import urlencode

    now = datetime.now(timezone.utc)
    server_ms = int(now.timestamp() * 1000)

    class ScanAdapter:
        source = "Binance USD-M Futures public REST API"
        def __init__(self):
            self.calls = []
        def _get_json(self, path, params=None):
            params = params or {}
            self.calls.append((path, dict(params)))
            if path == "/fapi/v1/time":
                return {"serverTime": server_ms}, "https://fapi.binance.com" + path
            if path == "/fapi/v1/exchangeInfo":
                return {"symbols":[{"symbol":"BTCUSDT","baseAsset":"BTC","quoteAsset":"USDT","contractType":"PERPETUAL","status":"TRADING"}]}, "https://fapi.binance.com" + path
            if path == "/fapi/v1/ticker/24hr":
                return [{"symbol":"BTCUSDT","quoteVolume":"1000000","lastPrice":"100","closeTime":server_ms-1000}], "https://fapi.binance.com" + path
            if path == "/fapi/v1/klines":
                interval = {"15m":900000,"1h":3600000,"4h":14400000}[params["interval"]]
                end = (server_ms // interval) * interval
                base = end - 200 * interval
                rows = []
                for index in range(200):
                    opened = base + index * interval
                    close = 100 + index * 0.1
                    rows.append([opened,str(close-0.05),str(close+0.1),str(close-0.1),str(close),"100",opened+interval-1,"10000",20,"50","5000","0"])
                return rows, "https://fapi.binance.com" + path + "?" + urlencode(params)
            raise AssertionError("Unexpected provider endpoint: " + path)

    adapter = ScanAdapter()
    scanner = BinanceFuturesSignalScanner(adapter, clock=lambda: now)
    report = scanner.scan(limit=1)
    assert report["status"] == "completed"
    assert report["last_successful_scan_at"] == report["completed_at"]
    assert report["eligible_symbol_count"] == 1
    assert report["scanned_symbol_count"] == 1
    assert report["coverage_pct"] == 100
    assert report["results"][0]["symbol"] == "BTCUSDT"
    assert report["results"][0]["signal"] == "WAIT"
    assert report["results"][0]["relative_strength_vs_btc"]["status"] == "available"
    assert report["results"][0]["relative_strength_vs_btc"]["average_excess_return_pct"] == 0.0
    assert set(report["results"][0]["timeframes"]) == {"15m","1h","4h"}
    assert len(adapter.calls) == 6
    assert not any("/premiumIndex" in path or "/openInterest" in path for path, _ in adapter.calls)


def test_scan_cache_is_scoped_to_requested_limit():
    class CacheAdapter:
        source = "Binance USD-M Futures public REST API"
        def __init__(self):
            self.calls = 0
        def _get_json(self, path, params=None):
            self.calls += 1
            if path == "/fapi/v1/time":
                return {"serverTime": int(datetime.now(timezone.utc).timestamp()*1000)}, "url"
            if path == "/fapi/v1/exchangeInfo":
                return {"symbols":[]}, "url"
            if path == "/fapi/v1/ticker/24hr":
                return [], "url"
            raise AssertionError(path)
    adapter = CacheAdapter()
    scanner = BinanceFuturesSignalScanner(adapter)
    first = scanner.scan(limit=1)
    second = scanner.scan(limit=1)
    assert first["cache_status"] == "fresh"
    assert second["cache_status"] == "cached"
    scanner.scan(limit=2)
    assert adapter.calls == 6


def test_binance_restriction_stops_market_scan_without_provider_rotation():
    from app.exchanges.binance_futures_research import BinanceFuturesResearchError
    class RestrictedAdapter:
        source = "Binance USD-M Futures public REST API"
        def __init__(self):
            self.calls = []
        def _get_json(self, path, params=None):
            self.calls.append(path)
            raise BinanceFuturesResearchError("HTTP 418", status_code=418, retry_after="60")
    adapter = RestrictedAdapter()
    report = BinanceFuturesSignalScanner(adapter).scan(limit=1)
    assert report["status"] == "unavailable"
    assert report["provider_restriction"]["active"] is True
    assert report["provider_restriction"]["http_status"] == 418
    assert adapter.calls == ["/fapi/v1/time"]


def test_duplicate_ticker_with_malformed_first_row_excludes_symbol():
    markets = {"symbols":[{"symbol":"BTCUSDT","baseAsset":"BTC","quoteAsset":"USDT","contractType":"PERPETUAL","status":"TRADING"}]}
    tickers = [
        {"symbol":"BTCUSDT","quoteVolume":"NaN","lastPrice":"1"},
        {"symbol":"BTCUSDT","quoteVolume":"10","lastPrice":"1"},
    ]
    rows, _, duplicates = BinanceFuturesSignalScanner._discover(markets, tickers)
    assert rows == []
    assert duplicates == 1


def test_malformed_base_asset_is_not_an_eligible_perpetual():
    markets = {"symbols":[{"symbol":"BTCUSDT","baseAsset":None,"quoteAsset":"USDT","contractType":"PERPETUAL","status":"TRADING"}]}
    tickers = [{"symbol":"BTCUSDT","quoteVolume":"10","lastPrice":"1"}]
    rows, _, _ = BinanceFuturesSignalScanner._discover(markets, tickers)
    assert rows == []


def test_open_candle_is_excluded_and_cannot_satisfy_minimum_history():
    interval = 900_000
    now = (1_800_000_000_000 // interval) * interval
    received = datetime.fromtimestamp(now / 1000, timezone.utc)
    base = now - 200 * interval
    rows = [[base+i*interval, "10", "12", "9", "11", "100", base+(i+1)*interval-1, "1000", 10, "50", "500", "0"] for i in range(200)]
    with pytest.raises(ValueError, match="Insufficient completed history"):
        BinanceFuturesSignalScanner._validate_candles(rows, symbol="BTCUSDT", timeframe="15m", server_time_ms=now-1, received_at=received)


def test_missing_interval_and_timeframe_misalignment_are_rejected():
    interval = 900_000
    now = (1_800_000_000_000 // interval) * interval
    received = datetime.fromtimestamp(now / 1000, timezone.utc)
    base = now - 200 * interval
    rows = [[base+i*interval, "10", "12", "9", "11", "100", base+(i+1)*interval-1, "1000", 10, "50", "500", "0"] for i in range(200)]
    gap = [row[:] for row in rows]
    for row in gap[100:]:
        row[0] += interval
        row[6] += interval
    received_after_shift = datetime.fromtimestamp((now + interval) / 1000, timezone.utc)
    with pytest.raises(ValueError, match="gap or overlap"):
        BinanceFuturesSignalScanner._validate_candles(gap, symbol="BTCUSDT", timeframe="15m", server_time_ms=now + interval, received_at=received_after_shift)
    with pytest.raises(ValueError, match="misaligned"):
        BinanceFuturesSignalScanner._validate_candles(rows, symbol="BTCUSDT", timeframe="1h", server_time_ms=now, received_at=received)


def test_stale_completed_candles_are_rejected():
    interval = 900_000
    now = (1_800_000_000_000 // interval) * interval
    base = now - 200 * interval
    rows = [[base+i*interval, "10", "12", "9", "11", "100", base+(i+1)*interval-1, "1000", 10, "50", "500", "0"] for i in range(200)]
    received = datetime.fromtimestamp((now + interval*3) / 1000, timezone.utc)
    with pytest.raises(ValueError, match="stale"):
        BinanceFuturesSignalScanner._validate_candles(rows, symbol="BTCUSDT", timeframe="15m", server_time_ms=now, received_at=received)


@pytest.mark.parametrize("status", [403, 418, 429, 451])
def test_all_binance_restriction_statuses_stop_without_provider_rotation(status):
    from app.exchanges.binance_futures_research import BinanceFuturesResearchError
    class RestrictedAdapter:
        source = "Binance USD-M Futures public REST API"
        def __init__(self):
            self.calls = []
        def _get_json(self, path, params=None):
            self.calls.append(path)
            raise BinanceFuturesResearchError("restricted", status_code=status, retry_after="60")
    adapter = RestrictedAdapter()
    report = BinanceFuturesSignalScanner(adapter).scan(limit=1)
    assert report["status"] == "unavailable"
    assert report["provider_restriction"]["active"] is True
    assert report["provider_restriction"]["http_status"] == status
    assert report["last_successful_scan_at"] is None
    assert adapter.calls == ["/fapi/v1/time"]


def test_btc_relative_strength_uses_only_exactly_aligned_completed_candle_windows():
    def timeframe(return_pct, *, end="2026-12-26T12:00:00+00:00"):
        return {
            "status": "complete",
            "analysis": {
                "window_start_timestamp": "2026-12-18T00:00:00+00:00",
                "window_end_timestamp": end,
                "candle_count": 200,
                "period_return_pct": return_pct,
            },
        }

    btc = {"symbol": "BTCUSDT", "timeframes": {frame: timeframe(4.0) for frame in ("15m", "1h", "4h")}}
    eth = {"symbol": "ETHUSDT", "timeframes": {frame: timeframe(6.0) for frame in ("15m", "1h", "4h")}}
    BinanceFuturesSignalScanner._add_btc_relative_strength([btc, eth])
    assert btc["relative_strength_vs_btc"]["status"] == "available"
    assert btc["relative_strength_vs_btc"]["average_excess_return_pct"] == 0.0
    assert eth["relative_strength_vs_btc"]["status"] == "available"
    assert eth["relative_strength_vs_btc"]["average_excess_return_pct"] == 2.0
    assert all(
        eth["timeframes"][frame]["analysis"]["relative_strength_vs_btc_pct"] == 2.0
        for frame in ("15m", "1h", "4h")
    )

    eth["timeframes"]["4h"] = timeframe(6.0, end="2026-12-25T20:00:00+00:00")
    BinanceFuturesSignalScanner._add_btc_relative_strength([btc, eth])
    assert eth["relative_strength_vs_btc"]["status"] == "partial"
    assert eth["timeframes"]["4h"]["analysis"]["relative_strength_vs_btc_pct"] is None
    assert eth["timeframes"]["4h"]["analysis"]["relative_strength_status"] == "unavailable"


def test_btc_relative_strength_is_unavailable_when_benchmark_is_missing():
    alt = {
        "symbol": "SOLUSDT",
        "timeframes": {
            frame: {
                "status": "complete",
                "analysis": {
                    "window_start_timestamp": "2026-12-18T00:00:00+00:00",
                    "window_end_timestamp": "2026-12-26T12:00:00+00:00",
                    "candle_count": 200,
                    "period_return_pct": 8.0,
                },
            }
            for frame in ("15m", "1h", "4h")
        },
    }
    BinanceFuturesSignalScanner._add_btc_relative_strength([alt])
    assert alt["relative_strength_vs_btc"]["status"] == "unavailable"
    assert alt["relative_strength_vs_btc"]["average_excess_return_pct"] is None


def test_sell_requires_full_bearish_alignment_and_volume_confirmation():
    rows = {
        frame: {"status":"complete","analysis":{
            "direction":"bearish","trend_direction":"bearish",
            "momentum_direction":"bearish","relative_volume":1.2,
            "conflicting_indicators":[],
        }}
        for frame in ("15m","1h","4h")
    }
    signal = BinanceFuturesSignalScanner._signal(rows)
    assert signal["direction"] == "SELL"
    assert signal["score"] >= 90
    assert set(signal["components"]) == {"trend_alignment","momentum_alignment","relative_volume_support"}
