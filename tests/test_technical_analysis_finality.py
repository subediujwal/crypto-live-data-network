from app import main
from app.cache import TTLCache


class ExchangeClockAwareFakeBinance:
    def __init__(self):
        self.clock_calls = 0
        self.kline_server_times = []

    def get_server_time_ms(self):
        self.clock_calls += 1
        return 1_800_000_000_000

    def get_klines(self, symbol, interval, limit, *, server_time_ms=None):
        self.kline_server_times.append(server_time_ms)
        candles = []
        for index in range(50):
            close = 100 + index
            candles.append({
                "open_time": f"2026-12-25T{index % 24:02d}:00:00+00:00",
                "close_time": f"2026-12-25T{(index + 1) % 24:02d}:00:00+00:00",
                "open": close - 0.5,
                "high": close + 1,
                "low": close - 1,
                "close": close,
                "volume": 10,
                "is_closed": index < 49,
            })
        return {
            "exchange": "binance",
            "symbol": symbol,
            "timeframe": interval,
            "source": "Binance Spot OHLCV",
            "source_url": "https://data-api.binance.vision/api/v3/klines",
            "received_at": "2026-12-25T00:00:00+00:00",
            "completion_time_reference": "exchange_server_time",
            "completion_time_timestamp": "2027-01-15T08:00:00+00:00",
            "timestamp_semantics": "open and close candle boundaries",
            "data_status": "timestamped_candles",
            "live_verified": False,
            "candles": candles,
        }

    def get_recent_trade(self, symbol, max_age_seconds=30):
        from app.exchanges.binance import ExchangeDataError
        raise ExchangeDataError("trade fixture intentionally unavailable")


def test_binance_indicator_analysis_uses_exchange_clock_and_excludes_forming_candle(monkeypatch):
    adapter = ExchangeClockAwareFakeBinance()
    monkeypatch.setattr(main, "binance_adapter", adapter)
    monkeypatch.setattr(
        main,
        "_BINANCE_ANALYSIS_CACHE",
        TTLCache(ttl_seconds=15, max_entries=8),
    )

    payload, cache_status, cache_age = main._get_binance_analysis_payload(
        "BTCUSDT", "1h", 100
    )

    assert adapter.clock_calls == 1
    assert adapter.kline_server_times == [1_800_000_000_000]
    assert payload["market"]["completion_time_reference"] == "exchange_server_time"
    assert payload["analysis"]["completed_candles_only"] is True
    assert payload["analysis"]["sample_size"] == 49
    assert payload["analysis"]["latest_close"] == 148
    assert cache_status == "fresh"
    assert cache_age == 0.0


def test_hourly_research_summary_uses_exchange_clock_for_binance_candles(monkeypatch):
    adapter = ExchangeClockAwareFakeBinance()
    monkeypatch.setattr(main, "binance_adapter", adapter)
    monkeypatch.setattr(
        main,
        "_RESEARCH_SUMMARY_CANDLE_CACHE",
        TTLCache(ttl_seconds=15, max_entries=8),
    )

    report = main.get_research_summary("ETHUSDT", interval="1h", limit=100)

    assert adapter.clock_calls == 1
    assert adapter.kline_server_times == [1_800_000_000_000]
    assert report["candle_window"]["completion_time_reference"] == "exchange_server_time"
    assert report["candle_window"]["completion_time_timestamp"] == "2027-01-15T08:00:00+00:00"
    assert report["candle_window"]["last_candle_close"] == "2026-12-25T02:00:00+00:00"
    assert report["candle_window"]["completed_candles_only"] is True
    assert report["technical_analysis"]["sample_size"] == 49
    assert report["data_quality"]["recent_trade_live_verified"] is False
