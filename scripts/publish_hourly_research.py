#!/usr/bin/env python3
"""Collect hourly, provenance-preserving multi-venue research snapshots.

This script runs from GitHub Actions. It calls the existing public research API,
then commits a compact latest report and a 24-run history to the repository.
It never places trades and never creates market data or indicators itself.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

SYMBOLS = ("BTCUSDT", "ETHUSDT", "BNBUSDT", "XRPUSDT", "SOLUSDT")
TIMEFRAME = "1h"
CANDLE_LIMIT = 100
HISTORY_LIMIT = 24
REQUEST_TIMEOUT_SECONDS = 180
ATTEMPTS = 2


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def validate_summary(payload: dict, symbol: str) -> dict:
    """Fail closed unless the API returns the exact completed-candle provenance contract."""
    request = payload.get("request")
    window = payload.get("candle_window")
    analysis = payload.get("technical_analysis")
    quality = payload.get("data_quality")
    if not all(isinstance(item, dict) for item in (request, window, analysis, quality)):
        raise ValueError("Research API response is missing request, candle-window, analysis or quality metadata.")
    if request.get("symbol") != symbol or request.get("timeframe") != TIMEFRAME:
        raise ValueError("Research API returned a different symbol or timeframe.")
    if request.get("requested_candles") != CANDLE_LIMIT:
        raise ValueError("Research API returned an unexpected requested candle count.")
    if request.get("primary_exchange") != "binance":
        raise ValueError("Research API primary venue is not Binance Spot as configured.")
    exchange = window.get("exchange")
    if exchange not in {"binance", "bybit"} or request.get("exchange") != exchange:
        raise ValueError("Research API venue identity is missing or inconsistent.")
    if not isinstance(request.get("fallback_used"), bool):
        raise ValueError("Research API fallback usage is not explicitly reported.")
    if (exchange == "bybit") is not request.get("fallback_used"):
        raise ValueError("Research API venue does not match its primary/fallback designation.")
    fallback = window.get("fallback")
    if not isinstance(fallback, dict) or fallback.get("used") is not request.get("fallback_used"):
        raise ValueError("Research API fallback metadata is missing or inconsistent.")
    if request.get("fallback_used") and (
        fallback.get("from") != "binance" or not request.get("fallback_reason")
        or fallback.get("reason") != request.get("fallback_reason")
    ):
        raise ValueError("Research API Bybit fallback reason/source is not explicitly reported.")
    if not request.get("fallback_used") and (
        fallback.get("from") is not None or fallback.get("reason") is not None
        or request.get("fallback_reason") is not None
    ):
        raise ValueError("Research API reports fallback metadata despite using the primary venue.")
    if window.get("completion_time_reference") != "exchange_server_time":
        raise ValueError("Research API did not verify candle finality against exchange server time.")
    if window.get("source_timestamp_semantics") != "last_completed_candle_close_time":
        raise ValueError("Research API source timestamp is not the latest completed candle close.")
    if window.get("completed_candles_only") is not True or analysis.get("completed_candles_only") is not True:
        raise ValueError("Research API indicators are not explicitly restricted to completed candles.")
    if window.get("candle_continuity") != "verified" or quality.get("candle_integrity_verified") is not True:
        raise ValueError("Research API candle continuity/integrity is not verified.")
    data_status = window.get("data_status")
    freshness = window.get("freshness")
    expected_freshness = "fresh" if data_status == "completed_candle_analysis" else "partial"
    if data_status not in {"completed_candle_analysis", "partial_candle_window"}:
        raise ValueError("Research API candle-window completeness status is missing or invalid.")
    if not isinstance(freshness, dict) or freshness.get("status") != expected_freshness:
        raise ValueError("Research API candle-window freshness status is inconsistent.")
    if window.get("source_timestamp") != window.get("latest_completed_candle_close_time"):
        raise ValueError("Research API source timestamp does not match its latest completed candle.")
    completed_count = window.get("completed_candle_count")
    sample_size = analysis.get("sample_size")
    if (isinstance(completed_count, bool) or not isinstance(completed_count, int)
            or isinstance(sample_size, bool) or not isinstance(sample_size, int)
            or completed_count < 34 or sample_size != completed_count):
        raise ValueError("Research API indicator sample size does not match its completed candle count.")
    if window.get("max_source_age_ms") != 3_615_000 or window.get("max_receipt_age_ms") != 30_000:
        raise ValueError("Research API freshness thresholds do not match the hourly publisher contract.")
    candle_count = window.get("candle_count")
    if (isinstance(candle_count, bool) or not isinstance(candle_count, int)
            or candle_count < completed_count or candle_count > CANDLE_LIMIT):
        raise ValueError("Research API candle count is missing or inconsistent with completed history.")
    if ((data_status == "completed_candle_analysis" and candle_count != CANDLE_LIMIT)
            or (data_status == "partial_candle_window" and candle_count >= CANDLE_LIMIT)):
        raise ValueError("Research API completeness label does not match the returned candle count.")
    for age_key, limit_key in (("source_age_ms", "max_source_age_ms"),
                               ("receipt_age_ms", "max_receipt_age_ms")):
        age, maximum = window.get(age_key), window.get(limit_key)
        if (isinstance(age, bool) or not isinstance(age, (int, float))
                or isinstance(maximum, bool) or not isinstance(maximum, (int, float))
                or age < -5_000 or age > maximum):
            raise ValueError(f"Research API {age_key} is missing, invalid or outside its freshness limit.")
    trade = payload.get("market_observation")
    trade_verified = quality.get("recent_trade_live_verified")
    if not isinstance(trade_verified, bool):
        raise ValueError("Research API recent-trade verification status is not explicit.")
    if trade is not None and (
        not isinstance(trade, dict) or trade.get("exchange") != exchange
        or not isinstance(trade.get("live_verified"), bool)
    ):
        raise ValueError("Research API mixed trade and candle venues or omitted trade verification.")
    if trade_verified and (trade is None or trade.get("live_verified") is not True):
        raise ValueError("Research API claims a verified trade without a matching verified trade observation.")
    if trade is not None and trade.get("live_verified") is not trade_verified:
        raise ValueError("Research API trade verification flag does not match its quality summary.")
    return payload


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
            if not isinstance(payload, dict) or payload.get("report_type") != "market_research_summary":
                raise ValueError("Research API returned an unexpected report schema.")
            return validate_summary(payload, symbol)
        except (HTTPError, URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError) as exc:
            last_error = f"{type(exc).__name__}: {exc}"
            if attempt + 1 < ATTEMPTS:
                time.sleep(8)
    raise RuntimeError(last_error or "Research request failed.")


def build_snapshot(
    results: list[dict], errors: list[dict], generated_at: str,
    started_at: str | None = None, generation_mode: str = "github_actions_manual",
) -> dict:
    """Build a status-bearing hourly report without upgrading historical candles to live data."""
    partial_symbols = [
        item.get("request", {}).get("symbol")
        for item in results
        if item.get("candle_window", {}).get("data_status") == "partial_candle_window"
    ]
    if results and not errors and not partial_symbols:
        status = "completed"
    elif results:
        status = "partial"
    else:
        status = "unavailable"
    sources = sorted({
        str(item.get("candle_window", {}).get("exchange", "unknown")).lower()
        for item in results
    })
    return {
        "schema_version": "1.0",
        "report_type": "hourly_market_research",
        "status": status,
        "generation_mode": generation_mode,
        "started_at": started_at or generated_at,
        "generated_at": generated_at,
        "scheduled_interval_hours": 1,
        "source": "Binance Spot primary with separately attributed Bybit Spot fallback via the existing research API",
        "sources": sources,
        "fallback_used": any(item.get("request", {}).get("fallback_used") is True for item in results),
        "partial_symbols": partial_symbols,
        "coverage": list(SYMBOLS),
        "timeframe": TIMEFRAME,
        "requested_candles": CANDLE_LIMIT,
        "reports": results,
        "errors": errors,
        "limitations": [
            "Coverage is limited to the five named Binance Spot USDT pairs; it is not a scan of every listed cryptocurrency.",
            "Indicators describe historical OHLCV candles and are not predictions or trading instructions.",
            "Candle data is not latest-trade verification. A recent trade is labelled verified only when its exchange event time passes the API freshness check.",
            "The hourly GitHub Actions schedule can be delayed or skipped; the displayed next time is an estimate, not a guarantee.",
        ],
    }


def _history_entry(snapshot: dict) -> dict:
    return {
        "generated_at": snapshot["generated_at"],
        "status": snapshot["status"],
        "generation_mode": snapshot.get("generation_mode", "unknown"),
        "sources": snapshot.get("sources", []),
        "fallback_used": snapshot.get("fallback_used", False),
        "symbols_completed": len(snapshot["reports"]) - len(snapshot.get("partial_symbols", [])),
        "symbols_failed": len(snapshot["errors"]),
        "symbols_partial": len(snapshot.get("partial_symbols", [])),
        "symbols": [
            {
                "symbol": item.get("request", {}).get("symbol"),
                "latest_close": item.get("technical_analysis", {}).get("latest_close"),
                "trend": item.get("technical_analysis", {}).get("trend"),
                "rsi_14": item.get("technical_analysis", {}).get("rsi_14"),
                "exchange": item.get("candle_window", {}).get("exchange"),
                "recent_trade_live_verified": item.get("data_quality", {}).get("recent_trade_live_verified", False),
                "data_status": item.get("candle_window", {}).get("data_status"),
            }
            for item in snapshot["reports"]
        ],
    }


def publish(snapshot: dict, output_dir: Path) -> None:
    """Write the latest attempt, preserve the last successful report, and bound history."""
    output_dir.mkdir(parents=True, exist_ok=True)
    latest_path = output_dir / "latest.json"
    history_path = output_dir / "history.json"
    last_successful_path = output_dir / "last-successful.json"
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
    latest_path.write_text(json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if snapshot.get("reports"):
        last_successful_path.write_text(
            json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    history_path.write_text(json.dumps(history, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def run(base_url: str, output_dir: Path, generation_mode: str | None = None) -> dict:
    started_at = utc_now().isoformat()
    results, errors = [], []
    for symbol in SYMBOLS:
        try:
            results.append(fetch_summary(base_url, symbol))
        except Exception as exc:  # A failed symbol must not erase successful research for others.
            errors.append({"symbol": symbol, "error": str(exc), "data_status": "unavailable"})
    generated_at = utc_now().isoformat()
    event_name = os.getenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    resolved_mode = generation_mode or (
        "github_actions_scheduled" if event_name == "schedule" else "github_actions_manual"
    )
    snapshot = build_snapshot(results, errors, generated_at, started_at, resolved_mode)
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
    return 1 if snapshot["status"] == "unavailable" else 0


if __name__ == "__main__":
    raise SystemExit(main())
