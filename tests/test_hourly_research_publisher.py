from datetime import datetime, timezone
import json

from scripts.publish_hourly_research import (
    HISTORY_LIMIT,
    SYMBOLS,
    build_snapshot,
    publish,
)


def _report(symbol):
    return {
        "report_type": "market_research_summary",
        "request": {"symbol": symbol, "timeframe": "1h", "exchange": "bybit", "fallback_used": True},
        "technical_analysis": {"latest_close": 100.0, "trend": "bullish", "rsi_14": 55.0},
        "data_quality": {"recent_trade_live_verified": True},
        "candle_window": {"exchange": "bybit", "live_verified": False},
    }


def test_hourly_snapshot_labels_complete_and_preserves_candle_quality():
    snapshot = build_snapshot([_report("BTCUSDT")], [], "2026-12-24T12:00:00+00:00")
    assert snapshot["status"] == "completed"
    assert snapshot["scheduled_interval_hours"] == 1
    assert snapshot["coverage"] == list(SYMBOLS)
    assert snapshot["reports"][0]["candle_window"]["live_verified"] is False
    assert snapshot["sources"] == ["bybit"]
    assert snapshot["fallback_used"] is True
    assert any("never latest-trade verification" in item for item in snapshot["limitations"])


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
