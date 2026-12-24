import json
from datetime import datetime, timezone

from app.analysis.signals import build_research_signal
from scripts import run_signal_cycle


def _analyst_report(symbol="BTCUSDT"):
    scenario = {
        "entry_reference_range": {"low":104,"high":106,"trigger":105},
        "invalidation_level":95,"targets":[120,135],
        "risk_reward":{"target_1":1.5,"target_2":3.0},
        "confidence":{"score":80,"label":"high"},
    }
    return {
        "symbol":symbol,"generated_at":"2026-12-24T00:00:00+00:00",
        "research_status":"conditional_scenarios","research_bias":"bullish_research_bias",
        "data_quality":{"status":"verified"},"scenarios":{"bullish":scenario,"bearish":None},
        "current_market":{"price":100,"quote_currency":"USDT","live_verified":True},
        "timeframes":[],"no_opportunity_reasons":[],
    }


def test_signal_cycle_writes_daily_archive_and_performance_summary(tmp_path, monkeypatch):
    monkeypatch.setattr(run_signal_cycle.binance_adapter,"get_top_usdt_symbols",
                        lambda limit: {"symbols":["BTCUSDT","ETHUSDT"],"universe_count":2,"source":"test"})
    monkeypatch.setattr(run_signal_cycle,"get_ai_analyst_report",
                        lambda symbol: _analyst_report(symbol))
    result=run_signal_cycle.run_cycle(
        tmp_path,scan_limit=2,now=datetime(2026,12,24,0,0,tzinfo=timezone.utc)
    )
    assert result["run"]["summary"]["symbols_scanned"] == 2
    assert result["run"]["summary"]["bullish"] == 2
    assert result["performance"]["total_records"] == 2
    assert result["performance"]["durable"] is True
    assert result["archive_file"].endswith("runs.json")
    day=json.loads((tmp_path/"2026"/"12"/"24"/"runs.json").read_text())
    assert len(day["runs"]) == 1
    saved=json.loads((tmp_path/"performance.json").read_text())
    assert saved["total_records"] == 2


def test_signal_cycle_updates_prior_pending_outcome_before_new_scan(tmp_path, monkeypatch):
    old_signal=build_research_signal(_analyst_report(),generated_at="2026-12-23T20:00:00+00:00")
    run={"run_id":"old","generated_at":"2026-12-23T20:00:00+00:00","signals":[old_signal]}
    old_path=tmp_path/"2026"/"12"/"23"/"runs.json"
    old_path.parent.mkdir(parents=True)
    old_path.write_text(json.dumps({"date":"2026-12-23","runs":[run]}))
    monkeypatch.setattr(run_signal_cycle.binance_adapter,"get_klines",lambda *args,**kwargs:{
        "candles":[
            {"high":"110","low":"100","close":"106","is_closed":True,
             "close_time":"2026-12-23T22:00:00+00:00"},
            {"high":"121","low":"104","close":"115","is_closed":True,
             "close_time":"2026-12-24T00:00:00+00:00"},
        ]
    })
    monkeypatch.setattr(run_signal_cycle.binance_adapter,"get_top_usdt_symbols",
                        lambda limit: {"symbols":[],"universe_count":0,"source":"test"})
    result=run_signal_cycle.run_cycle(
        tmp_path,scan_limit=2,now=datetime(2026,12,24,1,0,tzinfo=timezone.utc)
    )
    updated=json.loads(old_path.read_text())["runs"][0]["signals"][0]
    assert updated["outcome"]["status"] == "target_1_hit"
    assert result["run"]["summary"]["outcomes_evaluated"] == 1
    assert result["performance"]["wins"] == 1


def test_signal_cycle_rechecks_awaiting_entry_until_trigger_or_expiry(tmp_path, monkeypatch):
    old_signal = build_research_signal(
        _analyst_report(), generated_at="2026-12-24T00:00:00+00:00"
    )
    run = {"run_id": "old-awaiting", "generated_at": "2026-12-24T00:00:00+00:00",
           "signals": [old_signal]}
    old_path = tmp_path / "2026" / "12" / "24" / "runs.json"
    old_path.parent.mkdir(parents=True)
    old_path.write_text(json.dumps({"date":"2026-12-24","runs":[run]}))
    candles = [
        {"high": "104", "low": "96", "close": "101", "is_closed": True,
         "close_time": "2026-12-24T01:00:00+00:00"},
        {"high": "110", "low": "104", "close": "106", "is_closed": True,
         "close_time": "2026-12-24T02:00:00+00:00"},
        {"high": "121", "low": "106", "close": "120", "is_closed": True,
         "close_time": "2026-12-24T03:00:00+00:00"},
    ]
    monkeypatch.setattr(run_signal_cycle.binance_adapter, "get_klines", lambda *args, **kwargs: {
        "candles": candles
    })
    monkeypatch.setattr(run_signal_cycle.binance_adapter, "get_top_usdt_symbols",
                        lambda limit: {"symbols": [], "universe_count": 0, "source": "test"})

    run_signal_cycle.run_cycle(
        tmp_path, scan_limit=1, now=datetime(2026, 12, 24, 1, 0, tzinfo=timezone.utc)
    )
    first = json.loads(old_path.read_text())["runs"][0]["signals"][0]
    assert first["outcome"]["status"] == "awaiting_entry"

    run_signal_cycle.run_cycle(
        tmp_path, scan_limit=1, now=datetime(2026, 12, 24, 3, 0, tzinfo=timezone.utc)
    )
    second = json.loads(old_path.read_text())["runs"][0]["signals"][0]
    assert second["outcome"]["status"] == "target_1_hit"


def test_four_hour_workflow_installs_dependencies_from_project_metadata():
    from pathlib import Path

    workflow = Path(".github/workflows/four-hour-signals.yml").read_text(encoding="utf-8")
    assert "python -m pip install -e ." in workflow
    assert "requirements.txt" not in workflow
