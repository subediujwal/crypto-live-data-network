"""Generate one four-hour market scan and update a versioned signal archive."""
from __future__ import annotations

import argparse
import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.analysis.signals import (
    build_research_signal,
    evaluate_research_signal,
    summarize_signal_performance,
)
from app.main import binance_adapter, get_ai_analyst_report


def _parse_time(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _write_json(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8")


def _load_days(archive_dir: Path):
    days = []
    for path in sorted(archive_dir.glob("[0-9][0-9][0-9][0-9]/[0-9][0-9]/[0-9][0-9]/runs.json")):
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(value, dict) and isinstance(value.get("runs"), list):
                days.append((path, value))
        except (OSError, json.JSONDecodeError):
            continue
    return days

def _evaluate_pending(archive_dir: Path, now: datetime):
    evaluated_count = 0
    errors = []
    now_ms = int(now.timestamp() * 1000)
    for path, day_archive in _load_days(archive_dir):
        changed = False
        for run in day_archive.get("runs", []):
            for signal in run.get("signals", []):
                outcome = signal.get("outcome") or {}
                if signal.get("status") != "active" or outcome.get("status") not in ("pending", "awaiting_entry"):
                    continue
                try:
                    start_ms = int(_parse_time(signal["generated_at"]).timestamp() * 1000)
                    candles = binance_adapter.get_klines(
                        signal["symbol"], "4h", 4,
                        start_time_ms=start_ms, end_time_ms=now_ms,
                    ).get("candles", [])
                    completed_after_start = [
                        candle for candle in candles
                        if candle.get("is_closed") is True
                        and _parse_time(candle.get("close_time") or candle.get("open_time")) > _parse_time(signal["generated_at"])
                    ]
                    if not completed_after_start:
                        continue
                    updated = evaluate_research_signal(signal, completed_after_start, evaluated_at=now.isoformat())
                    new_outcome = updated.get("outcome", {})
                    if new_outcome != outcome:
                        signal["outcome"] = new_outcome
                        if new_outcome.get("status") not in ("pending", "awaiting_entry"):
                            evaluated_count += 1
                        changed = True
                except Exception as exc:  # retain pending state when outcome data cannot be fetched
                    errors.append({"signal_id": signal.get("signal_id"), "error": str(exc)})
        if changed:
            _write_json(path, day_archive)
    return evaluated_count, errors

def run_cycle(archive_dir: Path, *, scan_limit: int = 10, now: datetime | None = None):
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    generated_at = now.astimezone(timezone.utc).isoformat()
    evaluated_count, evaluation_errors = _evaluate_pending(archive_dir, now)
    universe = binance_adapter.get_top_usdt_symbols(limit=scan_limit)
    signals, errors = [], []
    for symbol in universe["symbols"]:
        try:
            report = get_ai_analyst_report(symbol)
            signals.append(build_research_signal(report, generated_at=generated_at, expiry_hours=4))
        except Exception as exc:
            errors.append({"symbol": symbol, "error": str(exc)})
    run_id = now.strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8]
    summary = {
        "symbols_selected": len(universe["symbols"]),
        "symbols_scanned": len(signals),
        "signals_created": len(signals),
        "bullish": sum(signal["direction"] == "bullish" for signal in signals),
        "bearish": sum(signal["direction"] == "bearish" for signal in signals),
        "neutral": sum(signal["direction"] == "neutral" for signal in signals),
        "no_opportunity": sum(signal["direction"] == "no_opportunity" for signal in signals),
        "scan_errors": len(errors),
        "outcomes_evaluated": evaluated_count,
        "outcome_errors": len(evaluation_errors),
    }
    run = {
        "schema_version": "1.0",
        "run_id": run_id,
        "generated_at": generated_at,
        "status": "partial" if errors or evaluation_errors else "success",
        "universe": universe,
        "summary": summary,
        "signals": signals,
        "scan_errors": errors,
        "outcome_errors": evaluation_errors,
        "execution_enabled": False,
    }
    day_path = archive_dir / now.strftime("%Y/%m/%d") / "runs.json"
    day_archive = {"schema_version": "1.0", "date": now.strftime("%Y-%m-%d"), "runs": []}
    if day_path.exists():
        try:
            existing_day = json.loads(day_path.read_text(encoding="utf-8"))
            if isinstance(existing_day, dict) and isinstance(existing_day.get("runs"), list):
                day_archive = existing_day
        except (OSError, json.JSONDecodeError):
            pass
    day_archive["runs"].append(run)
    _write_json(day_path, day_archive)

    all_signals = [
        signal for _, existing_day in _load_days(archive_dir)
        for existing_run in existing_day.get("runs", [])
        for signal in existing_run.get("signals", [])
    ]
    performance = {
        "schema_version": "1.0",
        "data_status": "available",
        "storage_mode": "private_github_versioned_archive",
        "durable": True,
        "updated_at": generated_at,
        **summarize_signal_performance(all_signals),
        "methodology": "Only target hits and invalidations count as decisive outcomes. Same-candle stop/target collisions are ambiguous and excluded; pending and expired-unresolved records are excluded from win rate.",
        "execution_enabled": False,
    }
    _write_json(archive_dir / "performance.json", performance)
    return {"run": run, "performance": performance, "archive_file": str(day_path)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive-dir", required=True, type=Path)
    parser.add_argument("--scan-limit", default=10, type=int)
    args = parser.parse_args()
    if not 1 <= args.scan_limit <= 20:
        parser.error("--scan-limit must be between 1 and 20")
    result = run_cycle(args.archive_dir, scan_limit=args.scan_limit)
    print(json.dumps({
        "run_id": result["run"]["run_id"],
        "summary": result["run"]["summary"],
        "status": result["run"]["status"],
        "performance": result["performance"],
    }, indent=2))
    return 0 if result["run"]["status"] in ("success", "partial") else 1


if __name__ == "__main__":
    sys.exit(main())
