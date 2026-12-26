from copy import deepcopy
from datetime import datetime, timezone

import app.analysis.futures_scan_signal_pipeline as pipeline
import time

STEPS = {"15m": 900_000, "1h": 3_600_000, "4h": 14_400_000}


def _iso(value):
    return datetime.fromtimestamp(value / 1000, timezone.utc).isoformat()


def _section(interval, *, stale=False, status="available"):
    step = STEPS[interval]
    now_ms = int(time.time() * 1000)
    base = (now_ms // step) * step - 60 * step
    candles = []
    close = 100.0
    changes = [1, 1, -1, -1, 1, 1]
    for index in range(60):
        opened = base + index * step
        previous = close
        close += changes[index % len(changes)]
        candles.append({
            "open_time_ms": opened,
            "close_time_ms": opened + step - 1,
            "open": previous,
            "high": max(previous, close) + 0.5,
            "low": min(previous, close) - 0.5,
            "close": close,
            "volume": 200.0 if index == 59 else 100.0,
        })
    last_close = candles[-1]["close_time_ms"]
    return {
        "status": status,
        "source": "Binance USD-M Futures public REST API",
        "source_url": "https://fapi.binance.com/fapi/v1/klines",
        "source_timestamp": _iso(last_close),
        "received_at": _iso(last_close + 1_000),
        "finality_reference": "binance_server_time",
        "freshness": {"status": "stale" if stale else "fresh", "age_ms": 1_000, "max_age_ms": step * 2},
        "data": candles,
    }


def _scan_report():
    rows = []
    for symbol, rank in (("BTCUSDT", 1), ("ETHUSDT", 2)):
        rows.append({
            "symbol": symbol,
            "liquidity_rank": rank,
            "quote_volume_24h": 1_000_000 if rank == 1 else 500_000,
            "candles": {interval: _section(interval) for interval in STEPS},
        })
    return {
        "exchange": "binance_futures",
        "contract_type": "USD-M perpetual",
        "source": "Binance USD-M Futures public REST API",
        "generated_at": _iso(int(time.time() * 1000)),
        "status": "complete",
        "live_verified": False,
        "sections": {
            "server_time": {"status": "available"},
            "exchange_info": {"status": "available"},
            "tickers_24h": {"status": "available"},
        },
        "results": rows,
    }


def _fake_indicators(candles, quality_report, *, btc_candles=None, btc_quality_report=None):
    if quality_report.get("status") != "valid":
        return {"status": "rejected_quality"}
    relative = None
    if btc_candles is not None and isinstance(btc_quality_report, dict) and btc_quality_report.get("status") == "valid":
        relative = 0.0 if candles is btc_candles else 2.0
    return {
        "status": "available",
        "ema_12": {"value": 110.0},
        "ema_26": {"value": 100.0},
        "rsi_14": {"value": 60.0},
        "macd": {"histogram": {"value": 2.0}},
        "relative_volume": {"value": 1.8},
        "btc_relative_strength": {"status": "available" if relative is not None else "unavailable",
                                  "relative_return_pct_points": relative},
    }


def test_pipeline_composes_quality_indicators_and_buy_sell_wait_rules(monkeypatch):
    monkeypatch.setattr(pipeline, "compute_futures_indicators", _fake_indicators)
    report = pipeline.build_usdm_futures_signal_report(_scan_report())
    assert report["status"] == "complete"
    assert report["live_verified"] is False
    assert report["coverage"]["signals_buy"] == 2
    assert report["coverage"]["signals_wait"] == 0
    by_symbol = {row["symbol"]: row for row in report["results"]}
    assert by_symbol["ETHUSDT"]["signal"] == "BUY"
    assert by_symbol["BTCUSDT"]["signal"] == "BUY"
    assert by_symbol["BTCUSDT"]["signal_status"] == "candidate"
    assert by_symbol["BTCUSDT"]["benchmark_comparison"]["is_self_comparison"] is True
    assert by_symbol["ETHUSDT"]["ruleset_version"] == "usdm-mtf-candidate-v2"
    assert by_symbol["ETHUSDT"]["valid_until_ms"] > report["freshness_checked_at_ms"]
    assert "data" not in by_symbol["ETHUSDT"]["timeframes"]["15m"]


def test_missing_or_invalid_btc_benchmark_fails_closed_for_other_symbols(monkeypatch):
    monkeypatch.setattr(pipeline, "compute_futures_indicators", _fake_indicators)
    report = _scan_report()
    report["results"][0]["candles"]["4h"]["freshness"]["status"] = "stale"
    result = pipeline.build_usdm_futures_signal_report(report)
    eth = next(row for row in result["results"] if row["symbol"] == "ETHUSDT")
    assert eth["signal"] == "WAIT"
    assert eth["signal_status"] == "unavailable"
    assert result["coverage"]["benchmark_timeframes_valid"] == 2


def test_partial_asset_timeframe_cannot_produce_directional_signal(monkeypatch):
    monkeypatch.setattr(pipeline, "compute_futures_indicators", _fake_indicators)
    report = _scan_report()
    report["results"][1]["candles"]["1h"]["status"] = "partial"
    result = pipeline.build_usdm_futures_signal_report(report)
    eth = next(row for row in result["results"] if row["symbol"] == "ETHUSDT")
    assert eth["signal"] == "WAIT"
    assert eth["signal_status"] == "unavailable"
    assert eth["timeframes"]["1h"]["quality_report"]["status"] == "invalid"


def test_future_timestamp_and_missing_finality_fail_quality_gate(monkeypatch):
    monkeypatch.setattr(pipeline, "compute_futures_indicators", _fake_indicators)
    report = _scan_report()
    section = report["results"][1]["candles"]["15m"]
    section["finality_reference"] = "local_clock"
    result = pipeline.build_usdm_futures_signal_report(report)
    eth = next(row for row in result["results"] if row["symbol"] == "ETHUSDT")
    assert eth["signal"] == "WAIT"
    assert eth["signal_status"] == "unavailable"


def test_bad_scan_envelope_returns_unavailable_without_results():
    result = pipeline.build_usdm_futures_signal_report({"exchange": "binance_spot"})
    assert result["status"] == "unavailable"
    assert result["results"] == []
    assert result["live_verified"] is False


def test_pipeline_does_not_mutate_input_report(monkeypatch):
    monkeypatch.setattr(pipeline, "compute_futures_indicators", _fake_indicators)
    report = _scan_report()
    original = deepcopy(report)
    pipeline.build_usdm_futures_signal_report(report)
    assert report == original


def test_minimum_candle_parameter_is_validated():
    try:
        pipeline.build_usdm_futures_signal_report(_scan_report(), min_candles=20)
    except ValueError as exc:
        assert "35 through 499" in str(exc)
    else:
        raise AssertionError("min_candles below indicator warmup must be rejected")


def test_top_level_status_is_unavailable_when_every_symbol_fails_quality(monkeypatch):
    monkeypatch.setattr(pipeline, "compute_futures_indicators", _fake_indicators)
    report = _scan_report()
    for row in report["results"]:
        for section in row["candles"].values():
            section["freshness"]["status"] = "stale"
    result = pipeline.build_usdm_futures_signal_report(report)
    assert result["status"] == "unavailable"
    assert result["coverage"]["usable_symbols"] == 0
    assert result["coverage"]["unavailable"] == 2


def test_top_level_status_is_partial_when_some_symbols_are_unavailable(monkeypatch):
    monkeypatch.setattr(pipeline, "compute_futures_indicators", _fake_indicators)
    report = _scan_report()
    report["results"][1]["candles"]["1h"]["status"] = "partial"
    result = pipeline.build_usdm_futures_signal_report(report)
    assert result["status"] == "partial"
    assert result["coverage"]["usable_symbols"] == 1
    assert result["coverage"]["unavailable"] == 1


def test_minimum_candle_parameter_cannot_exceed_scanner_limit():
    try:
        pipeline.build_usdm_futures_signal_report(_scan_report(), min_candles=500)
    except ValueError as exc:
        assert "35 through 499" in str(exc)
    else:
        raise AssertionError("min_candles above scanner cap must be rejected")


def test_pipeline_marks_old_candle_sections_unavailable_using_current_time():
    report = _scan_report()
    now_ms = int(time.time() * 1000) + 24 * 60 * 60 * 1000
    result = pipeline.build_usdm_futures_signal_report(report, now_ms=now_ms)

    assert result["freshness_checked_at_ms"] == now_ms
    assert result["status"] == "unavailable"
    assert all(row["signal"] == "WAIT" for row in result["results"])
    assert all(row["signal_status"] == "unavailable" for row in result["results"])
    assert all(
        "latest_candle_stale_or_future" in row["timeframes"][interval]["quality_report"]["reasons"]
        for row in result["results"]
        for interval in STEPS
    )
