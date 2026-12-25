from datetime import datetime, timezone
import json

import pytest

from scripts.publish_hourly_research import (
    HISTORY_LIMIT,
    SYMBOLS,
    build_snapshot,
    publish,
    run,
    validate_summary,
)


def _report(symbol, exchange="binance", fallback_used=False):
    close_time = "2026-12-25T12:00:00+00:00"
    return {
        "report_type": "market_research_summary",
        "request": {
            "symbol": symbol, "timeframe": "1h", "requested_candles": 100,
            "primary_exchange": "binance", "exchange": exchange, "fallback_used": fallback_used,
            "fallback_reason": "Binance primary validation failed" if fallback_used else None,
        },
        "technical_analysis": {
            "latest_close": 100.0, "trend": "bullish", "rsi_14": 55.0,
            "sample_size": 99, "completed_candles_only": True,
        },
        "data_quality": {
            "recent_trade_live_verified": True, "candle_integrity_verified": True,
        },
        "candle_window": {
            "live_verified": False, "exchange": exchange,
            "fallback": {"used": fallback_used, "from": "binance" if fallback_used else None,
                         "reason": "Binance primary validation failed" if fallback_used else None},
            "completion_time_reference": "exchange_server_time",
            "source_timestamp_semantics": "last_completed_candle_close_time",
            "source_timestamp": close_time, "latest_completed_candle_close_time": close_time,
            "completed_candles_only": True, "candle_continuity": "verified",
            "data_status": "completed_candle_analysis", "freshness": {"status": "fresh"},
            "completed_candle_count": 99, "candle_count": 100,
            "source_age_ms": 1000, "max_source_age_ms": 3615000,
            "receipt_age_ms": 500, "max_receipt_age_ms": 30000,
        },
        "market_observation": {
            "exchange": exchange, "live_verified": True, "price": "100",
        },
    }


def test_hourly_snapshot_labels_complete_and_preserves_candle_quality():
    snapshot = build_snapshot([_report("BTCUSDT")], [], "2026-12-24T12:00:00+00:00", generation_mode="github_actions_scheduled")
    assert snapshot["status"] == "completed"
    assert snapshot["scheduled_interval_hours"] == 1
    assert snapshot["generation_mode"] == "github_actions_scheduled"
    assert snapshot["sources"] == ["binance"]
    assert snapshot["fallback_used"] is False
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


def test_publish_preserves_last_successful_report_when_latest_attempt_is_unavailable(tmp_path):
    out = tmp_path / "research"
    successful = build_snapshot([_report("BTCUSDT")], [], "2026-12-24T12:00:00+00:00")
    publish(successful, out)
    saved = json.loads((out / "last-successful.json").read_text())

    unavailable = build_snapshot([], [{"symbol": "BTCUSDT", "error": "API unavailable"}],
                                 "2026-12-24T13:00:00+00:00")
    publish(unavailable, out)

    latest = json.loads((out / "latest.json").read_text())
    preserved = json.loads((out / "last-successful.json").read_text())
    assert latest["status"] == "unavailable"
    assert preserved == saved
    assert preserved["generated_at"] == "2026-12-24T12:00:00+00:00"


def test_hourly_snapshot_records_real_venue_and_fallback_usage():
    bybit = _report("BTCUSDT")
    bybit = _report("BTCUSDT", exchange="bybit", fallback_used=True)
    snapshot = build_snapshot([bybit], [], "2026-12-24T12:00:00+00:00")
    assert snapshot["sources"] == ["bybit"]
    assert snapshot["fallback_used"] is True
    assert snapshot["source"].startswith("Binance Spot primary")
    assert snapshot["generation_mode"] == "github_actions_manual"


def test_run_labels_scheduled_event_and_publishes_all_five_markets(monkeypatch, tmp_path):
    import scripts.publish_hourly_research as publisher

    monkeypatch.setenv("GITHUB_EVENT_NAME", "schedule")
    monkeypatch.setattr(publisher, "fetch_summary", lambda base_url, symbol: _report(symbol))
    snapshot = run("https://example.invalid", tmp_path)

    assert snapshot["generation_mode"] == "github_actions_scheduled"
    assert snapshot["status"] == "completed"
    assert len(snapshot["reports"]) == len(SYMBOLS)
    saved = json.loads((tmp_path / "latest.json").read_text())
    assert saved["generation_mode"] == "github_actions_scheduled"


def test_publisher_validates_completed_candle_contract_and_same_venue_trade():
    valid = _report("BTCUSDT")
    assert validate_summary(valid, "BTCUSDT") is valid

    bad_finality = _report("BTCUSDT")
    bad_finality["candle_window"]["completion_time_reference"] = "local_clock"
    with pytest.raises(ValueError, match="exchange server time"):
        validate_summary(bad_finality, "BTCUSDT")

    mixed_venue = _report("BTCUSDT", exchange="bybit", fallback_used=True)
    mixed_venue["market_observation"]["exchange"] = "binance"
    with pytest.raises(ValueError, match="mixed trade and candle venues"):
        validate_summary(mixed_venue, "BTCUSDT")

    wrong_sample = _report("BTCUSDT")
    wrong_sample["technical_analysis"]["sample_size"] = 100
    with pytest.raises(ValueError, match="sample size"):
        validate_summary(wrong_sample, "BTCUSDT")

    stale = _report("BTCUSDT")
    stale["candle_window"]["source_age_ms"] = 3_615_001
    with pytest.raises(ValueError, match="freshness limit"):
        validate_summary(stale, "BTCUSDT")

    false_trade_claim = _report("BTCUSDT")
    false_trade_claim["market_observation"]["live_verified"] = False
    with pytest.raises(ValueError, match="verified trade"):
        validate_summary(false_trade_claim, "BTCUSDT")


def test_short_but_valid_candle_windows_mark_the_hourly_snapshot_partial():
    report = _report("BTCUSDT")
    report["candle_window"]["data_status"] = "partial_candle_window"
    report["candle_window"]["freshness"]["status"] = "partial"
    report["candle_window"]["candle_count"] = 99
    report["candle_window"]["completed_candle_count"] = 98
    report["technical_analysis"]["sample_size"] = 98
    validate_summary(report, "BTCUSDT")

    snapshot = build_snapshot([report], [], "2026-12-25T12:00:00+00:00")
    assert snapshot["status"] == "partial"
    assert snapshot["partial_symbols"] == ["BTCUSDT"]
    history = _history_entry(snapshot)
    assert history["symbols_partial"] == 1
    assert history["symbols_completed"] == 0
