from copy import deepcopy
from datetime import datetime, timezone
import time

from app.analysis.binance_futures_candle_scanner import BinanceFuturesCandleScanner
from app.exchanges.binance_futures_research import BinanceFuturesResearchAdapter


class FakeFuturesAdapter(BinanceFuturesResearchAdapter):
    def __init__(self, markets, ticker_rows, *, kline_rows=None, failure=None):
        super().__init__(http_get=lambda *_: b"{}")
        self.markets = markets
        self.ticker_rows = ticker_rows
        self.kline_rows = kline_rows or []
        self.failure = failure
        self.calls = []

    def _get_json(self, path, params=None):
        self.calls.append((path, params))
        if self.failure and path == self.failure[0]:
            raise self.failure[1]
        if path == "/fapi/v1/time":
            return {"serverTime": int(time.time() * 1000)}, self.base_url + path
        if path == "/fapi/v1/exchangeInfo":
            return {"symbols": self.markets}, self.base_url + path
        if path == "/fapi/v1/ticker/24hr":
            return self.ticker_rows, self.base_url + path
        if path == "/fapi/v1/klines":
            return self.kline_rows, self.base_url + path
        raise AssertionError(f"Unexpected endpoint: {path}")


def market(symbol="BTCUSDT", base="BTC"):
    return {
        "symbol": symbol, "baseAsset": base, "quoteAsset": "USDT",
        "marginAsset": "USDT", "contractType": "PERPETUAL", "status": "TRADING",
    }


def ticker(symbol="BTCUSDT", volume="1000000"):
    return {
        "symbol": symbol, "quoteVolume": volume,
        "closeTime": int(time.time() * 1000),
    }


def kline(interval_ms=60_000, count=30):
    now = int(time.time() * 1000)
    rows = []
    for index in range(count):
        open_time = now - (count - index) * interval_ms
        close_time = open_time + interval_ms - 1
        rows.append([
            open_time, "100", "105", "99", "103", "10", close_time,
            "1030", 50, "6", "618", "0",
        ])
    return rows

def _save_checkpoint_with_deltas(saved, checkpoint):
    copied = deepcopy(checkpoint)
    state = copied["futures_scan"]
    if state.get("current_stage") == "completed" and isinstance(state.get("final_report"), dict):
        state["results_by_symbol"] = {}
    else:
        delta = state.pop("results_by_symbol_delta", {})
        cumulative = saved.setdefault("results_by_symbol", {})
        if isinstance(delta, dict):
            for symbol, market_delta in delta.items():
                existing = cumulative.setdefault(symbol, {"candles": {}})
                if isinstance(market_delta, dict):
                    existing.update({key: value for key, value in market_delta.items() if key != "candles"})
                    existing.setdefault("candles", {}).update(market_delta.get("candles", {}))
        state["results_by_symbol"] = deepcopy(cumulative)
    saved["checkpoint"] = copied



def test_scanner_uses_only_futures_discovery_and_three_candle_endpoints():
    adapter = FakeFuturesAdapter([market()], [ticker()], kline_rows=kline())
    result = BinanceFuturesCandleScanner(
        adapter, request_weight_budget=45, max_pairs=1, candle_limit=30
    ).scan()

    assert result["exchange"] == "binance_futures"
    assert result["status"] == "complete"
    assert result["universe"]["counts"]["eligible_perpetual_pairs"] == 1
    assert result["sections"]["candles"]["completed_symbol_interval_pairs"] == 3
    assert result["request_budget"]["weight_used"] == 45
    assert result["request_budget"]["max_concurrency"] == 1
    assert [call[0] for call in adapter.calls] == [
        "/fapi/v1/time", "/fapi/v1/exchangeInfo", "/fapi/v1/ticker/24hr",
        "/fapi/v1/klines", "/fapi/v1/klines", "/fapi/v1/klines",
    ]
    assert {call[1]["limit"] for call in adapter.calls if call[0] == "/fapi/v1/klines"} == {32}
    assert {call[1]["interval"] for call in adapter.calls if call[0] == "/fapi/v1/klines"} == {
        "15m", "1h", "4h"
    }
    assert all(
        section["finality_reference"] == "binance_server_time"
        for section in result["results"][0]["candles"].values()
    )


def test_scan_wide_weight_budget_stops_additional_candle_requests():
    markets = [market("BTCUSDT", "BTC"), market("ETHUSDT", "ETH")]
    adapter = FakeFuturesAdapter(markets, [ticker("BTCUSDT"), ticker("ETHUSDT")], kline_rows=kline())
    result = BinanceFuturesCandleScanner(
        adapter, request_weight_budget=45, max_pairs=2, candle_limit=30
    ).scan()

    assert result["request_budget"]["weight_used"] == 45
    assert result["request_budget"]["weight_remaining"] == 0
    assert result["sections"]["candles"]["completed_symbol_interval_pairs"] == 3
    assert result["sections"]["candles"]["budget_skipped_symbol_interval_pairs"] == 3
    assert len([call for call in adapter.calls if call[0] == "/fapi/v1/klines"]) == 3


def test_no_candles_requested_when_futures_discovery_fails():
    from app.exchanges.binance_futures_research import BinanceFuturesResearchError

    adapter = FakeFuturesAdapter(
        [market()], [ticker()],
        failure=("/fapi/v1/exchangeInfo", BinanceFuturesResearchError("denied", status_code=418)),
    )
    result = BinanceFuturesCandleScanner(adapter, request_weight_budget=45).scan()
    assert result["status"] == "unavailable"
    assert result["results"] is None
    assert not any(path == "/fapi/v1/klines" for path, _ in adapter.calls)
    assert result["sections"]["exchange_info"]["error"]["upstream_status"] == 418


def test_unavailable_server_time_prevents_candle_finality_guess():
    from app.exchanges.binance_futures_research import BinanceFuturesResearchError

    adapter = FakeFuturesAdapter(
        [market()], [ticker()],
        failure=("/fapi/v1/time", BinanceFuturesResearchError("blocked", status_code=403)),
    )
    result = BinanceFuturesCandleScanner(adapter, request_weight_budget=45).scan()
    assert result["status"] == "unavailable"
    assert result["sections"]["server_time"]["error"]["upstream_status"] == 403
    assert not any(path != "/fapi/v1/time" for path, _ in adapter.calls)


def test_scan_rejects_unrealistic_budget_and_pair_bounds():
    adapter = FakeFuturesAdapter([], [])
    for kwargs in ({"request_weight_budget": 41}, {"max_pairs": 101}, {"max_pairs": True}, {"candle_limit": 500}):
        try:
            BinanceFuturesCandleScanner(adapter, **kwargs)
        except ValueError:
            pass
        else:
            raise AssertionError(f"Expected ValueError for {kwargs}")



def test_short_candle_history_is_reported_partial_not_complete():
    adapter = FakeFuturesAdapter([market()], [ticker()], kline_rows=kline(count=5))
    result = BinanceFuturesCandleScanner(
        adapter, request_weight_budget=45, max_pairs=1, candle_limit=30
    ).scan()
    assert result["status"] == "partial"
    assert result["sections"]["candles"]["completed_symbol_interval_pairs"] == 0
    assert result["sections"]["candles"]["partial_symbol_interval_pairs"] == 3
    for section in result["results"][0]["candles"].values():
        assert section["status"] == "partial"
        assert section["returned_candles"] == 5
        assert section["error"]["requested_candles"] == 30



def test_missing_ticker_market_is_kept_in_coverage_but_not_candle_requested():
    adapter = FakeFuturesAdapter(
        [market("BTCUSDT", "BTC"), market("ETHUSDT", "ETH")],
        [ticker("BTCUSDT")],
        kline_rows=kline(),
    )
    result = BinanceFuturesCandleScanner(
        adapter, request_weight_budget=45, max_pairs=2, candle_limit=30
    ).scan()
    assert result["universe"]["counts"]["missing_tickers"] == 1
    assert result["sections"]["candles"]["completed_symbol_interval_pairs"] == 3
    assert result["sections"]["candles"]["ticker_unavailable_symbol_interval_pairs"] == 3
    assert len([call for call in adapter.calls if call[0] == "/fapi/v1/klines"]) == 3
    eth = next(row for row in result["results"] if row["symbol"] == "ETHUSDT")
    assert all(
        section["status"] == "not_requested_ticker_unavailable"
        for section in eth["candles"].values()
    )



def test_checkpoint_resume_skips_completed_intervals_and_preserves_scan_weight():
    class SimulatedCrash(RuntimeError):
        pass

    markets = [market()]
    tickers = [ticker()]
    first_adapter = FakeFuturesAdapter(markets, tickers, kline_rows=kline())
    scanner = BinanceFuturesCandleScanner(
        first_adapter, request_weight_budget=46, max_pairs=1, candle_limit=30
    )
    saved = {}

    def interrupt_after_first_interval(checkpoint, progress):
        _save_checkpoint_with_deltas(saved, checkpoint)
        state = checkpoint["futures_scan"]
        row = state.get("results_by_symbol_delta", state.get("results_by_symbol", {})).get("BTCUSDT")
        if row and "15m" in row.get("candles", {}):
            raise SimulatedCrash("simulate worker restart after checkpoint")

    try:
        scanner.scan(checkpoint_callback=interrupt_after_first_interval)
    except SimulatedCrash:
        pass
    else:
        raise AssertionError("expected simulated worker interruption")

    resume_adapter = FakeFuturesAdapter(markets, tickers, kline_rows=kline())
    resumed = BinanceFuturesCandleScanner(
        resume_adapter, request_weight_budget=46, max_pairs=1, candle_limit=30
    ).scan(checkpoint=saved["checkpoint"])

    assert resumed["request_budget"]["weight_used"] == 46
    assert resumed["sections"]["candles"]["completed_symbol_interval_pairs"] == 3
    resumed_intervals = [
        params["interval"] for path, params in resume_adapter.calls
        if path == "/fapi/v1/klines"
    ]
    assert resumed_intervals == ["1h", "4h"]
    assert resumed["status"] == "complete"


def test_provider_block_is_persisted_and_not_retried_after_restart():
    from app.exchanges.binance_futures_research import BinanceFuturesResearchError

    class SimulatedCrash(RuntimeError):
        pass

    class BlockOnHourlyAdapter(FakeFuturesAdapter):
        def _get_json(self, path, params=None):
            if path == "/fapi/v1/klines" and params and params.get("interval") == "1h":
                self.calls.append((path, params))
                raise BinanceFuturesResearchError("temporarily banned", status_code=418)
            return super()._get_json(path, params)

    first = BlockOnHourlyAdapter([market()], [ticker()], kline_rows=kline())
    saved = {}

    def crash_after_persisting_provider_block(checkpoint, progress):
        _save_checkpoint_with_deltas(saved, checkpoint)
        if checkpoint["futures_scan"]["provider_halted"]:
            raise SimulatedCrash("simulate restart immediately after 418")

    try:
        BinanceFuturesCandleScanner(
            first, request_weight_budget=45, max_pairs=1, candle_limit=30
        ).scan(checkpoint_callback=crash_after_persisting_provider_block)
    except SimulatedCrash:
        pass
    else:
        raise AssertionError("expected simulated restart after provider block")

    assert [params["interval"] for path, params in first.calls if path == "/fapi/v1/klines"] == ["15m", "1h"]

    class NeverCallAdapter(FakeFuturesAdapter):
        def _get_json(self, path, params=None):
            raise AssertionError("provider-blocked job must not retry after restart")

    resumed = BinanceFuturesCandleScanner(
        NeverCallAdapter([market()], [ticker()], kline_rows=kline()),
        request_weight_budget=45, max_pairs=1, candle_limit=30,
    ).scan(checkpoint=saved["checkpoint"])
    assert resumed["sections"]["candles"]["provider_circuit_breaker"]["halted"] is True
    assert resumed["sections"]["candles"]["provider_halted_symbol_interval_pairs"] == 1
    assert set(resumed["results"][0]["candles"]) == {"15m", "1h", "4h"}
    assert resumed["results"][0]["candles"]["4h"]["status"] == "not_requested_provider_halted"


def test_budget_exhaustion_checkpoint_does_not_spend_more_weight_after_restart():
    class SimulatedCrash(RuntimeError):
        pass

    markets = [market("BTCUSDT", "BTC"), market("ETHUSDT", "ETH")]
    tickers = [ticker("BTCUSDT"), ticker("ETHUSDT")]
    first = FakeFuturesAdapter(markets, tickers, kline_rows=kline())
    saved = {}

    def crash_after_budget_stop(checkpoint, progress):
        _save_checkpoint_with_deltas(saved, checkpoint)
        if checkpoint["futures_scan"]["budget_exhausted"]:
            raise SimulatedCrash("simulate restart after request budget exhaustion")

    try:
        BinanceFuturesCandleScanner(
            first, request_weight_budget=45, max_pairs=2, candle_limit=30
        ).scan(checkpoint_callback=crash_after_budget_stop)
    except SimulatedCrash:
        pass
    else:
        raise AssertionError("expected simulated restart after budget exhaustion")

    used_before_restart = saved["checkpoint"]["futures_scan"]["weight_used"]

    class NeverCallAdapter(FakeFuturesAdapter):
        def _get_json(self, path, params=None):
            raise AssertionError("budget-exhausted job must not issue a new request")

    resumed = BinanceFuturesCandleScanner(
        NeverCallAdapter(markets, tickers, kline_rows=kline()),
        request_weight_budget=45, max_pairs=2, candle_limit=30,
    ).scan(checkpoint=saved["checkpoint"])
    assert resumed["request_budget"]["weight_used"] == used_before_restart
    assert resumed["sections"]["candles"]["budget_skipped_symbol_interval_pairs"] > 0



def test_resume_rejects_old_ticker_snapshot_before_requesting_more_candles():
    class SimulatedCrash(RuntimeError):
        pass

    saved = {}
    first = FakeFuturesAdapter([market()], [ticker()], kline_rows=kline())

    def interrupt_after_first_interval(checkpoint, progress):
        _save_checkpoint_with_deltas(saved, checkpoint)
        row = checkpoint["futures_scan"].get("results_by_symbol_delta", checkpoint["futures_scan"].get("results_by_symbol", {})).get("BTCUSDT")
        if row and "15m" in row.get("candles", {}):
            raise SimulatedCrash("stop after first interval")

    try:
        BinanceFuturesCandleScanner(
            first, request_weight_budget=46, max_pairs=1, candle_limit=30
        ).scan(checkpoint_callback=interrupt_after_first_interval)
    except SimulatedCrash:
        pass
    else:
        raise AssertionError("expected simulated restart")

    saved["checkpoint"]["futures_scan"]["universe_full"]["pairs"][0]["ticker_close_time_ms"] -= 120_000
    resume_adapter = FakeFuturesAdapter([market()], [ticker()], kline_rows=kline())
    report = BinanceFuturesCandleScanner(
        resume_adapter, request_weight_budget=46, max_pairs=1, candle_limit=30
    ).scan(checkpoint=saved["checkpoint"])

    assert report["status"] == "partial"
    assert report["universe"]["coverage"]["resume_ticker_freshness"]["selected_stale"] == 1
    assert report["results"][0]["candles"]["1h"]["status"] == "not_requested_ticker_unavailable"
    assert [path for path, _ in resume_adapter.calls] == ["/fapi/v1/time"]



def test_official_kline_weight_bands_and_top_50_default_budget():
    weight = BinanceFuturesCandleScanner._kline_weight
    assert weight(99) == 1
    assert weight(100) == 2
    assert weight(499) == 2
    assert weight(500) == 5
    assert weight(1000) == 5
    assert weight(1001) == 10
    assert BinanceFuturesCandleScanner.DEFAULT_REQUEST_WEIGHT_BUDGET == 342
    assert 42 + 50 * 3 * 2 == BinanceFuturesCandleScanner.DEFAULT_REQUEST_WEIGHT_BUDGET


def test_default_100_candle_scan_charges_two_weight_per_kline_request():
    adapter = FakeFuturesAdapter([market()], [ticker()], kline_rows=kline(count=100))
    result = BinanceFuturesCandleScanner(
        adapter, request_weight_budget=48, max_pairs=1, candle_limit=100
    ).scan()
    assert result["status"] == "complete"
    assert result["request_budget"]["weight_used"] == 48
    assert result["request_budget"]["weight_per_kline_request"] == 2
    assert [params["limit"] for path, params in adapter.calls if path == "/fapi/v1/klines"] == [102, 102, 102]


def test_budget_minimum_accounts_for_kline_weight_band():
    adapter = FakeFuturesAdapter([], [])
    try:
        BinanceFuturesCandleScanner(adapter, request_weight_budget=43, candle_limit=100)
    except ValueError as exc:
        assert "at least 44" in str(exc)
    else:
        raise AssertionError("default 100-candle requests require discovery plus two kline weight")



def test_completed_checkpoint_keeps_one_final_report_copy_only():
    adapter = FakeFuturesAdapter([market()], [ticker()], kline_rows=kline())
    saved = {}
    report = BinanceFuturesCandleScanner(
        adapter, request_weight_budget=45, max_pairs=1, candle_limit=30
    ).scan(checkpoint_callback=lambda checkpoint, progress: saved.update(checkpoint=deepcopy(checkpoint)))
    state = saved["checkpoint"]["futures_scan"]
    assert state["final_report"] == report
    assert state["results_by_symbol"] == {}
    assert state["universe_full"] is None



def test_ticker_freshness_is_snapshotted_once_before_slow_sequential_scan():
    # Simulate a scan that takes 100 seconds, beyond the 90-second ticker
    # freshness threshold. The ranked ticker snapshot remains valid for this
    # scan; candle finality is independently checked for every response.
    ticks = iter([0.0, 100.0])
    markets = [market("BTCUSDT", "BTC"), market("ETHUSDT", "ETH")]
    tickers = [ticker("BTCUSDT"), ticker("ETHUSDT")]
    adapter = FakeFuturesAdapter(markets, tickers, kline_rows=kline())
    report = BinanceFuturesCandleScanner(
        adapter, request_weight_budget=48, max_pairs=2, candle_limit=30,
        max_ticker_age_ms=90_000, monotonic_clock=lambda: next(ticks),
    ).scan()

    assert report["status"] == "complete"
    freshness = report["universe"]["coverage"]["ticker_freshness_at_scan_start"]
    assert freshness["selected_fresh"] == 2
    assert freshness["selected_stale"] == 0
    assert freshness["scan_elapsed_ms"] == 100_000
    assert "evaluated once" in freshness["interpretation"]
    assert [params["symbol"] for path, params in adapter.calls if path == "/fapi/v1/klines"] == [
        "BTCUSDT", "BTCUSDT", "BTCUSDT", "ETHUSDT", "ETHUSDT", "ETHUSDT",
    ]
    eth = next(row for row in report["results"] if row["symbol"] == "ETHUSDT")
    assert eth["ticker_status"] == "fresh"
    assert all(section["status"] == "available" for section in eth["candles"].values())



def test_resume_finalizes_all_completed_intervals_without_extra_server_time_request():
    class SimulatedCrash(RuntimeError):
        pass

    saved = {}
    first = FakeFuturesAdapter([market()], [ticker()], kline_rows=kline())

    def crash_after_all_intervals(checkpoint, progress):
        _save_checkpoint_with_deltas(saved, checkpoint)
        row = checkpoint["futures_scan"].get("results_by_symbol_delta", checkpoint["futures_scan"].get("results_by_symbol", {})).get("BTCUSDT")
        if row and set(row.get("candles", {})) == {"15m", "1h", "4h"}:
            raise SimulatedCrash("restart after last interval checkpoint")

    try:
        BinanceFuturesCandleScanner(
            first, request_weight_budget=45, max_pairs=1, candle_limit=30
        ).scan(checkpoint_callback=crash_after_all_intervals)
    except SimulatedCrash:
        pass
    else:
        raise AssertionError("expected simulated restart after last interval")

    class NeverCallAdapter(FakeFuturesAdapter):
        def _get_json(self, path, params=None):
            raise AssertionError("completed scan must finalize without provider requests")

    resumed = BinanceFuturesCandleScanner(
        NeverCallAdapter([market()], [ticker()], kline_rows=kline()),
        request_weight_budget=45, max_pairs=1, candle_limit=30,
    ).scan(checkpoint=saved["checkpoint"])
    assert resumed["status"] == "complete"
    assert resumed["request_budget"]["weight_used"] == 45


def test_two_extra_kline_rows_preserve_full_history_when_boundary_closes_mid_request():
    interval_ms = {interval: 4 * 60 * 60 * 1000 for interval in BinanceFuturesCandleScanner.INTERVALS}
    boundary_ms = (int(time.time() * 1000) // interval_ms["4h"]) * interval_ms["4h"]
    server_time_ms = boundary_ms - 1_000

    class BoundaryAdapter(FakeFuturesAdapter):
        def _get_json(self, path, params=None):
            self.calls.append((path, params))
            if path == "/fapi/v1/time":
                return {"serverTime": server_time_ms}, self.base_url + path
            if path == "/fapi/v1/exchangeInfo":
                return {"symbols": self.markets}, self.base_url + path
            if path == "/fapi/v1/ticker/24hr":
                return [
                    {"symbol": "BTCUSDT", "quoteVolume": "1000000", "closeTime": server_time_ms - 1_000}
                ], self.base_url + path
            if path == "/fapi/v1/klines":
                step = interval_ms[params["interval"]]
                count = params["limit"]
                rows = []
                # The response arrives after the shared boundary: the last
                # two rows are the just-closed candle and the newly open one.
                for index in range(count):
                    open_time = boundary_ms - (count - 1 - index) * step
                    close_time = open_time + step - 1
                    rows.append([
                        open_time, "100", "105", "99", "103", "10", close_time,
                        "1030", 50, "6", "618", "0",
                    ])
                return rows, self.base_url + path
            raise AssertionError(f"Unexpected endpoint: {path}")

    adapter = BoundaryAdapter([market()], [ticker()], kline_rows=[])
    adapter.intervals_ms = interval_ms
    adapter.max_age_ms = {**adapter.max_age_ms, "server_time": 4 * 60 * 60 * 1000}
    report = BinanceFuturesCandleScanner(
        adapter, request_weight_budget=45, max_pairs=1, candle_limit=30
    ).scan()

    assert report["status"] == "complete"
    kline_calls = [params for path, params in adapter.calls if path == "/fapi/v1/klines"]
    assert [params["limit"] for params in kline_calls] == [32, 32, 32]
    for section in report["results"][0]["candles"].values():
        assert section["status"] == "available"
        assert section["returned_candles"] == 30
