from datetime import datetime, timezone
import json

from scripts.publish_hourly_research import (
    HISTORY_LIMIT,
    SYMBOLS,
    build_snapshot,
    publish,
    validate_summary,
)


def _report(symbol):
    return {
        "report_type": "market_research_summary",
        "request": {"exchange": "binance", "symbol": symbol, "timeframe": "1h", "fallback_used": False},
        "technical_analysis": {"latest_close": 100.0, "trend": "bullish", "rsi_14": 55.0},
        "data_quality": {"recent_trade_live_verified": True},
        "candle_window": {"exchange": "binance", "live_verified": False},
    }


def test_hourly_snapshot_labels_complete_and_preserves_candle_quality():
    snapshot = build_snapshot([_report("BTCUSDT")], [], "2026-12-24T12:00:00+00:00")
    assert snapshot["status"] == "completed"
    assert snapshot["generation_mode"] == "manual_workflow_archive"
    assert "scheduled_interval_hours" not in snapshot
    assert any("manual-only" in item for item in snapshot["limitations"])
    assert snapshot["coverage"] == list(SYMBOLS)
    assert snapshot["reports"][0]["candle_window"]["live_verified"] is False
    assert any("not latest-trade verification" in item for item in snapshot["limitations"])


def test_hourly_snapshot_marks_partial_and_unavailable_runs():
    partial = build_snapshot([_report("BTCUSDT")], [{"symbol": "ETHUSDT"}], "2026-12-24T12:00:00+00:00")
    unavailable = build_snapshot([], [{"symbol": "BTCUSDT"}], "2026-12-24T12:00:00+00:00")
    assert partial["status"] == "partial"
    assert unavailable["status"] == "unavailable"


def test_publish_keeps_latest_and_only_last_24_history_entries(tmp_path):
    out = tmp_path / "research"
    for hour in range(HISTORY_LIMIT + 3):
        stamp = datetime(2026, 12, 1, tzinfo=timezone.utc).replace(hour=hour % 24).isoformat()
        publish(build_snapshot([_report("BTCUSDT")], [], stamp), out)
    latest = json.loads((out / "latest.json").read_text())
    history = json.loads((out / "history.json").read_text())
    assert latest["report_type"] == "hourly_market_research"
    assert len(history["reports"]) == HISTORY_LIMIT
    assert history["reports"][-1]["generated_at"] == latest["generated_at"]
    assert history["reports"][0]["symbols"][0]["symbol"] == "BTCUSDT"


def test_publisher_rejects_bybit_fallback_even_with_server_timestamp():
    import pytest

    report = _report("BTCUSDT")
    report["request"].update({"exchange": "bybit", "fallback_used": True})
    report["candle_window"].update({
        "exchange": "bybit",
        "completion_time_reference": "bybit_response_server_time",
        "completed_candles_only": True,
        "completed_candle_count": 100,
        "last_completed_candle_close_time": "2026-12-24T12:00:00+00:00",
        "completion_time_timestamp": "2026-12-24T12:01:00+00:00",
        "live_verified": False,
    })
    report["technical_analysis"].update({"completed_candles_only": True, "sample_size": 100})
    with pytest.raises(ValueError, match="Binance Spot"):
        validate_summary(report, "BTCUSDT")


def test_publisher_accepts_exchange_verified_completed_candle_summary():
    report = _report("BTCUSDT")
    report["request"]["timeframe"] = "1h"
    report["candle_window"].update({
        "completion_time_reference": "exchange_server_time",
        "completed_candles_only": True,
        "completed_candle_count": 100,
        "last_completed_candle_close_time": "2026-12-24T12:00:00+00:00",
        "completion_time_timestamp": "2026-12-24T12:01:00+00:00",
        "live_verified": False,
    })
    report["technical_analysis"].update({"completed_candles_only": True, "sample_size": 100})
    validate_summary(report, "BTCUSDT")


def test_publisher_rejects_unverified_or_incomplete_candles():
    import pytest

    report = _report("BTCUSDT")
    report["request"]["timeframe"] = "1h"
    with pytest.raises(ValueError, match="exchange server time"):
        validate_summary(report, "BTCUSDT")

    report["candle_window"].update({
        "completion_time_reference": "exchange_server_time",
        "completed_candles_only": True,
        "completed_candle_count": 100,
        "last_completed_candle_close_time": "2026-12-24T12:00:00+00:00",
        "live_verified": False,
    })
    report["technical_analysis"].update({"completed_candles_only": True, "sample_size": 100})
    report["candle_window"]["completed_candles_only"] = False
    with pytest.raises(ValueError, match="completed-candle-only"):
        validate_summary(report, "BTCUSDT")


def test_publisher_rejects_stale_hourly_close_relative_to_exchange_clock():
    import pytest

    report = _report("BTCUSDT")
    report["candle_window"].update({
        "completion_time_reference": "exchange_server_time",
        "completed_candles_only": True,
        "completed_candle_count": 100,
        "last_completed_candle_close_time": "2026-12-24T10:00:00+00:00",
        "completion_time_timestamp": "2026-12-24T12:01:00+00:00",
        "live_verified": False,
    })
    report["technical_analysis"].update({"completed_candles_only": True, "sample_size": 100})
    with pytest.raises(ValueError, match="stale relative to exchange server time"):
        validate_summary(report, "BTCUSDT")


def test_publisher_rejects_insufficient_sample_and_naive_close_timestamp():
    import pytest

    report = _report("BTCUSDT")
    report["request"]["timeframe"] = "1h"
    report["candle_window"].update({
        "completion_time_reference": "exchange_server_time",
        "completed_candles_only": True,
        "completed_candle_count": 20,
        "last_completed_candle_close_time": "2026-12-24T12:00:00",
        "completion_time_timestamp": "2026-12-24T12:01:00+00:00",
        "live_verified": False,
    })
    report["technical_analysis"].update({"completed_candles_only": True, "sample_size": 20})
    with pytest.raises(ValueError, match="insufficient completed candle count"):
        validate_summary(report, "BTCUSDT")
    report["candle_window"]["completed_candle_count"] = 100
    report["technical_analysis"]["sample_size"] = 100
    with pytest.raises(ValueError, match="must include timezones"):
        validate_summary(report, "BTCUSDT")


def test_unavailable_attempt_preserves_last_successful_latest_report(tmp_path):
    out = tmp_path / "research"
    successful = build_snapshot([_report("BTCUSDT")], [], "2026-12-24T12:00:00+00:00")
    publish(successful, out)

    unavailable = build_snapshot(
        [],
        [{"symbol": symbol, "error": "upstream unavailable"} for symbol in SYMBOLS],
        "2026-12-24T13:00:00+00:00",
    )
    publish(unavailable, out)

    latest = json.loads((out / "latest.json").read_text())
    history = json.loads((out / "history.json").read_text())
    assert latest["generated_at"] == successful["generated_at"]
    assert latest["status"] == "completed"
    assert history["reports"][-1]["status"] == "unavailable"
    assert history["reports"][-1]["symbols_completed"] == 0
    assert history["reports"][-1]["symbols_failed"] == len(SYMBOLS)
