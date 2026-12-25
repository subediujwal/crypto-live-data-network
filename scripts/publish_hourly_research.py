#!/usr/bin/env python3
"""Collect hourly, provenance-preserving Binance research snapshots.

This script runs from GitHub Actions. It calls the existing public research API,
then commits a compact latest report and a 24-run history to the repository.
It never places trades and never creates market data or indicators itself.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

SYMBOLS = ("BTCUSDT", "ETHUSDT", "BNBUSDT", "XRPUSDT", "SOLUSDT")
TIMEFRAME = "1h"
CANDLE_LIMIT = 100
HISTORY_LIMIT = 24
MAX_HOURLY_CANDLE_AGE_SECONDS = 3_660
REQUEST_TIMEOUT_SECONDS = 180
ATTEMPTS = 2


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def validate_summary(payload: dict, symbol: str) -> None:
    """Reject research snapshots that cannot prove completed-candle integrity."""
    if not isinstance(payload, dict) or payload.get("report_type") != "market_research_summary":
        raise ValueError("Research API returned an unexpected report schema.")
    request = payload.get("request")
    window = payload.get("candle_window")
    analysis = payload.get("technical_analysis")
    if not isinstance(request, dict) or request.get("symbol") != symbol:
        raise ValueError("Research API returned a different market symbol.")
    if request.get("exchange") != "binance" or request.get("fallback_used") is not False:
        raise ValueError("Hourly archive only accepts Binance Spot primary data; Bybit fallback is not eligible.")
    if request.get("timeframe") != TIMEFRAME:
        raise ValueError("Research API returned a different timeframe.")
    if not isinstance(window, dict) or not isinstance(analysis, dict):
        raise ValueError("Research API omitted the candle window or technical analysis.")
    if window.get("exchange") != "binance":
        raise ValueError("Hourly archive only accepts Binance Spot candle windows.")
    if window.get("completion_time_reference") != "exchange_server_time":
        raise ValueError("Candle finality is not verified against exchange server time.")
    if window.get("completed_candles_only") is not True or analysis.get("completed_candles_only") is not True:
        raise ValueError("Research API did not confirm completed-candle-only analysis.")
    for label, value in (
        ("completed candle count", window.get("completed_candle_count")),
        ("analysis sample size", analysis.get("sample_size")),
    ):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 34:
            raise ValueError(f"Research API returned an insufficient {label}.")
    close_time = window.get("last_completed_candle_close_time")
    completion_time = window.get("completion_time_timestamp")
    try:
        parsed_close = datetime.fromisoformat(close_time)
        parsed_completion = datetime.fromisoformat(completion_time)
    except (TypeError, ValueError) as exc:
        raise ValueError("Research API omitted valid completed-close or exchange-time timestamps.") from exc
    if parsed_close.utcoffset() is None or parsed_completion.utcoffset() is None:
        raise ValueError("Completed-close and exchange-time timestamps must include timezones.")
    if parsed_close > parsed_completion:
        raise ValueError("Last completed candle close is later than the exchange completion-time reference.")
    if (parsed_completion - parsed_close).total_seconds() > MAX_HOURLY_CANDLE_AGE_SECONDS:
        raise ValueError("Last completed 1h candle is stale relative to exchange server time.")
    if window.get("live_verified") is not False:
        raise ValueError("Historical candles must not be labelled as live-trade verified.")


def fetch_summary(base_url: str, symbol: str) -> dict:
    """Fetch one existing research summary, retrying once for cold starts/transient errors."""
    url = (base_url.rstrip("/") + "/api/v1/research/summary/"
           + quote(symbol, safe="") + f"?interval={TIMEFRAME}&limit={CANDLE_LIMIT}")
    request = Request(url, headers={
        "Accept": "application/json",
        "User-Agent": "CryptoLiveDataNetwork-HourlyResearch/1.0",
    })
    last_error = None
    for attempt in range(ATTEMPTS):
        try:
            with urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
                payload = json.loads(response.read().decode("utf-8"))
            validate_summary(payload, symbol)
            return payload
        except (HTTPError, URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError) as exc:
            last_error = f"{type(exc).__name__}: {exc}"
            if attempt + 1 < ATTEMPTS:
                time.sleep(8)
    raise RuntimeError(last_error or "Research request failed.")


def build_snapshot(results: list[dict], errors: list[dict], generated_at: str, started_at: str | None = None) -> dict:
    """Build a status-bearing hourly report without upgrading historical candles to live data."""
    if results and not errors:
        status = "completed"
    elif results:
        status = "partial"
    else:
        status = "unavailable"
    return {
        "schema_version": "1.0",
        "report_type": "hourly_market_research",
        "status": status,
        "started_at": started_at or generated_at,
        "generated_at": generated_at,
        "generation_mode": "manual_workflow_archive",
        "source": "Binance Spot public REST API via the existing Crypto Live Data Network research API",
        "coverage": list(SYMBOLS),
        "timeframe": TIMEFRAME,
        "requested_candles": CANDLE_LIMIT,
        "reports": results,
        "errors": errors,
        "limitations": [
            "Coverage is limited to the five named Binance Spot USDT pairs; it is not a scan of every listed cryptocurrency.",
            "Indicators describe historical OHLCV candles and are not predictions or trading instructions.",
            "Candle data is not latest-trade verification. A recent trade is labelled verified only when its exchange event time passes the API freshness check.",
            "The GitHub Actions archive workflow is manual-only (workflow_dispatch); no automatic hourly schedule is configured.",
            "This archive is written only when an owner manually dispatches the workflow and the research API is reachable.",
        ],
    }


def _history_entry(snapshot: dict) -> dict:
    return {
        "generated_at": snapshot["generated_at"],
        "status": snapshot["status"],
        "symbols_completed": len(snapshot["reports"]),
        "symbols_failed": len(snapshot["errors"]),
        "symbols": [
            {
                "symbol": item.get("request", {}).get("symbol"),
                "latest_close": item.get("technical_analysis", {}).get("latest_close"),
                "trend": item.get("technical_analysis", {}).get("trend"),
                "rsi_14": item.get("technical_analysis", {}).get("rsi_14"),
                "recent_trade_live_verified": item.get("data_quality", {}).get("recent_trade_live_verified", False),
            }
            for item in snapshot["reports"]
        ],
    }


def publish(snapshot: dict, output_dir: Path) -> None:
    """Write latest.json and a bounded 24-run history file."""
    output_dir.mkdir(parents=True, exist_ok=True)
    latest_path = output_dir / "latest.json"
    history_path = output_dir / "history.json"
    history = {"schema_version": "1.0", "retention_runs": HISTORY_LIMIT, "reports": []}
    if history_path.exists():
        try:
            existing = json.loads(history_path.read_text(encoding="utf-8"))
            if isinstance(existing, dict) and isinstance(existing.get("reports"), list):
                history["reports"] = existing["reports"]
        except (OSError, json.JSONDecodeError):
            pass
    history["reports"].append(_history_entry(snapshot))
    history["reports"] = history["reports"][-HISTORY_LIMIT:]
    # Preserve the last report containing usable market research when a collection
    # attempt has zero successful symbols. The failed attempt remains in history.
    if snapshot.get("reports") or not latest_path.exists():
        latest_path.write_text(json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    history_path.write_text(json.dumps(history, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def run(base_url: str, output_dir: Path) -> dict:
    started_at = utc_now().isoformat()
    results, errors = [], []
    for symbol in SYMBOLS:
        try:
            results.append(fetch_summary(base_url, symbol))
        except Exception as exc:  # A failed symbol must not erase successful research for others.
            errors.append({"symbol": symbol, "error": str(exc), "data_status": "unavailable"})
    generated_at = utc_now().isoformat()
    snapshot = build_snapshot(results, errors, generated_at, started_at)
    publish(snapshot, output_dir)
    return snapshot


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="https://crypto-live-data-network-api.onrender.com")
    parser.add_argument("--output-dir", type=Path, default=Path("docs/research"))
    args = parser.parse_args()
    snapshot = run(args.base_url, args.output_dir)
    print(json.dumps({
        "generated_at": snapshot["generated_at"],
        "status": snapshot["status"],
        "symbols_completed": len(snapshot["reports"]),
        "symbols_failed": len(snapshot["errors"]),
    }))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
