import pytest

from app.storage.signals import SignalStore


def _signal(signal_id, symbol="BTCUSDT", direction="bullish"):
    return {
        "signal_id": signal_id,
        "symbol": symbol,
        "direction": direction,
        "status": "active" if direction in ("bullish", "bearish") else direction,
        "generated_at": "2026-12-24T00:00:00+00:00",
        "expires_at": "2026-12-24T04:00:00+00:00",
        "confidence_score": 75,
        "outcome": {"status": "pending", "r_multiple": None},
        "is_trading_signal": False,
        "execution_enabled": False,
    }


def test_signal_store_inserts_deduplicates_lists_and_updates_outcomes(tmp_path):
    store = SignalStore(tmp_path / "signals.sqlite3")
    signal = _signal("signal-1")
    assert store.insert_signal(signal) is True
    assert store.insert_signal(signal) is False
    assert len(store.list_signals(limit=10)) == 1
    assert store.list_active_signals()[0]["signal_id"] == "signal-1"
    outcome = {"status": "target_1_hit", "r_multiple": 1.5}
    assert store.update_outcome("signal-1", outcome) is True
    assert store.get_signal("signal-1")["outcome"]["status"] == "target_1_hit"
    assert store.list_active_signals() == []


def test_signal_store_records_scan_runs_and_reports_ephemeral_warning(tmp_path):
    store = SignalStore(tmp_path / "signals.sqlite3", storage_mode="ephemeral")
    store.insert_signal(_signal("signal-2"))
    store.record_scan_run("run-1", "2026-12-24T00:00:00+00:00", "success", {"scanned": 1})
    assert store.list_scan_runs()[0]["summary"]["scanned"] == 1
    summary = store.performance_summary()
    assert summary["total_records"] == 1
    assert summary["durable"] is False
    assert "may be lost" in summary["warning"]
    assert store.health()["signal_count"] == 1


def test_signal_store_can_be_explicitly_configured_as_persistent(tmp_path):
    store = SignalStore(tmp_path / "mounted" / "signals.sqlite3", storage_mode="persistent")
    assert store.health()["durable"] is True
    assert store.health()["warning"] is None


def test_signal_store_validates_pagination(tmp_path):
    store = SignalStore(tmp_path / "signals.sqlite3")
    with pytest.raises(ValueError):
        store.list_signals(limit=501)
