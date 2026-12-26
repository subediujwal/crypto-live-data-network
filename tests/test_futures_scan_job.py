import pytest

import app.analysis.futures_scan_job as runner


def _enable(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setenv("BINANCE_USDM_FUTURES_SCAN_ENABLED", "true")
    monkeypatch.setenv("BINANCE_USDM_FUTURES_DATA_USE_CLEARED", "true")


def _payload():
    return {
        "scanner_type": "binance_usdm_futures",
        "max_pairs": 50,
        "candle_limit": 100,
        "request_weight_budget": 342,
        "benchmark_symbol": "BTCUSDT",
    }


def test_job_runner_requires_private_mode_and_explicit_data_use_clearance(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "public")
    monkeypatch.setenv("BINANCE_USDM_FUTURES_SCAN_ENABLED", "true")
    monkeypatch.setenv("BINANCE_USDM_FUTURES_DATA_USE_CLEARED", "true")
    assert runner.usdm_futures_scan_gates_enabled() is False

    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setenv("BINANCE_USDM_FUTURES_DATA_USE_CLEARED", "false")
    assert runner.usdm_futures_scan_gates_enabled() is False

    monkeypatch.setenv("BINANCE_USDM_FUTURES_DATA_USE_CLEARED", "true")
    assert runner.usdm_futures_scan_gates_enabled() is True


def test_disabled_job_fails_before_creating_adapter(monkeypatch):
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setenv("BINANCE_USDM_FUTURES_SCAN_ENABLED", "false")
    monkeypatch.setenv("BINANCE_USDM_FUTURES_DATA_USE_CLEARED", "true")

    def forbidden_adapter():
        raise AssertionError("adapter must not be created while gates are closed")

    monkeypatch.setattr(runner, "BinanceFuturesResearchAdapter", forbidden_adapter)
    with pytest.raises(runner.FuturesScanJobDisabled):
        runner.run_usdm_futures_scan_job(_payload(), None)


@pytest.mark.parametrize(
    "patch",
    [
        {"scanner_type": "binance_spot"},
        {"max_pairs": 0},
        {"max_pairs": 101},
        {"candle_limit": 34},
        {"candle_limit": 101},
        {"request_weight_budget": 43},
        {"request_weight_budget": 1001},
        {"benchmark_symbol": "BTCUSD"},
    ],
)
def test_job_payload_validation_rejects_unsafe_or_unsupported_values(patch):
    payload = {**_payload(), **patch}
    with pytest.raises(ValueError):
        runner._validated_payload(payload)


def test_runner_resumes_scanner_and_builds_signal_report(monkeypatch):
    _enable(monkeypatch)
    captured = {}
    scan_report = {
        "status": "partial",
        "generated_at": "2026-12-26T00:00:00+00:00",
        "results": [],
    }
    signal_report = {"status": "unavailable", "results": [], "coverage": {"unavailable": 0}}

    class FakeScanner:
        def __init__(self, adapter, **kwargs):
            captured["adapter"] = adapter
            captured["scanner_config"] = kwargs

        def scan(self, *, checkpoint=None, checkpoint_callback=None):
            captured["checkpoint"] = checkpoint
            captured["checkpoint_callback"] = checkpoint_callback
            return scan_report

    monkeypatch.setattr(runner, "BinanceFuturesCandleScanner", FakeScanner)
    monkeypatch.setattr(runner, "build_usdm_futures_signal_report", lambda report, **kwargs: signal_report)
    adapter = object()
    checkpoint = {"schema_version": 1, "futures_scan": {"weight_used": 12}}
    callback = lambda *_: None

    result = runner.run_usdm_futures_scan_job(
        _payload(), checkpoint, callback, adapter=adapter
    )

    assert captured["adapter"] is adapter
    assert captured["scanner_config"] == {
        "request_weight_budget": 342,
        "max_pairs": 50,
        "candle_limit": 100,
    }
    assert captured["checkpoint"] is checkpoint
    assert captured["checkpoint_callback"] is callback
    assert result["status"] == "unavailable"
    assert result["scan_status"] == "partial"
    assert result["signals"] is signal_report
    assert result["live_verified"] is False
    assert result["trading_enabled"] is False
    assert result["orders_created"] is False
