#!/usr/bin/env python3
"""Collect hourly, provenance-preserving market research snapshots.

This script calls the existing read-only research API. It never places trades
and never fabricates market data or indicators.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import json
from pathlib import Path
import random
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

import sys

# Allow direct invocation by absolute script path from outside the repository.
_REPOSITORY_ROOT = str(Path(__file__).resolve().parents[1])
if _REPOSITORY_ROOT not in sys.path:
    sys.path.insert(0, _REPOSITORY_ROOT)

from app.analysis.candles import parse_utc_time

SYMBOLS = ("BTCUSDT", "ETHUSDT", "BNBUSDT", "XRPUSDT", "SOLUSDT")
TIMEFRAME = "1h"
CANDLE_LIMIT = 100
HISTORY_LIMIT = 24
REQUEST_TIMEOUT_SECONDS = 45
ATTEMPTS = 3
MAX_RETRY_DELAY_SECONDS = 30
RETRYABLE_HTTP_STATUSES = {408, 425, 429, 500, 502, 503, 504}


class ResearchFetchError(RuntimeError):
    """Structured failure from the research API, safe to store in a report."""

    def __init__(self, message: str, *, http_status: int | None = None,
                 retry_after: str | None = None, response_body: dict | None = None,
                 retryable: bool = False, attempts: int = 1):
        super().__init__(message)
        self.http_status = http_status
        self.retry_after = retry_after
        self.response_body = response_body
        self.retryable = retryable
        self.attempts = attempts

    def as_dict(self, symbol: str) -> dict:
        return {
            "symbol": symbol,
            "error": str(self),
            "http_status": self.http_status,
            "retry_after": self.retry_after,
            "upstream_detail": self.response_body,
            "retryable": self.retryable,
            "attempts": self.attempts,
            "data_status": "unavailable",
        }


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _parse_retry_after(value: str | None, now: datetime | None = None) -> float | None:
    """Return Retry-After seconds for delta-seconds or HTTP-date values."""
    if not value:
        return None
    try:
        seconds = float(value.strip())
        return max(0.0, seconds)
    except (TypeError, ValueError):
        pass
    try:
        target = parsedate_to_datetime(value)
        if target.tzinfo is None:
            target = target.replace(tzinfo=timezone.utc)
        return max(0.0, (target - (now or utc_now())).total_seconds())
    except (TypeError, ValueError, OverflowError):
        return None


def _decode_error_body(exc: HTTPError) -> dict | None:
    """Preserve bounded JSON error details without copying arbitrary HTML."""
    try:
        raw = exc.read(4096).decode("utf-8", "replace")
    except Exception:
        return None
    if not raw:
        return None
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {"response": parsed}
    except json.JSONDecodeError:
        return {"response_excerpt": raw[:1000]}


def _retry_delay(attempt: int, retry_after: str | None) -> float | None:
    """Bound retries; never retry earlier than a server Retry-After directive."""
    server_delay = _parse_retry_after(retry_after)
    if server_delay is not None:
        if server_delay > MAX_RETRY_DELAY_SECONDS:
            return None
        return min(MAX_RETRY_DELAY_SECONDS, server_delay + random.uniform(0.0, 0.5))
    return min(MAX_RETRY_DELAY_SECONDS, (2 ** (attempt - 1)) + random.uniform(0.0, 0.5))


def _verified_recent_trade(payload: dict, symbol: str) -> bool:
    """Independently verify same-venue identity and event-time freshness."""
    request_info = payload.get("request")
    quality = payload.get("data_quality")
    trade = payload.get("market_observation")
    window = payload.get("candle_window")
    if (
        not isinstance(request_info, dict)
        or request_info.get("symbol") != symbol
        or not isinstance(quality, dict)
        or quality.get("recent_trade_live_verified") is not True
        or not isinstance(trade, dict)
        or not isinstance(window, dict)
        or request_info.get("exchange") != window.get("exchange")
    ):
        return False
    if (trade.get("live_verified") is not True
            or trade.get("data_status") != "verified_recent_trade"
            or trade.get("symbol") != symbol
            or trade.get("exchange") != window.get("exchange")):
        return False
    event_time = parse_utc_time(trade.get("source_timestamp"))
    received_time = parse_utc_time(trade.get("received_at"))
    report_time = parse_utc_time(payload.get("generated_at"))
    if event_time is None or received_time is None or report_time is None:
        return False
    report_delay_ms = int((report_time - received_time).total_seconds() * 1000)
    if not -5_000 <= report_delay_ms <= 10_000:
        return False
    computed_age_ms = int((received_time - event_time).total_seconds() * 1000)
    if not -5_000 <= computed_age_ms <= 30_000:
        return False
    freshness = trade.get("freshness")
    if isinstance(freshness, dict):
        age_ms = freshness.get("age_ms")
        max_age_ms = freshness.get("max_age_ms")
    else:
        # Bybit's recent-trade adapter exposes source_age_ms rather than a
        # nested freshness object; retain the same 30-second verification cap.
        age_ms = trade.get("source_age_ms")
        max_age_ms = 30_000
    if (
        isinstance(age_ms, bool) or not isinstance(age_ms, (int, float))
        or isinstance(max_age_ms, bool) or not isinstance(max_age_ms, int)
        or not 1 <= max_age_ms <= 30_000
        or not -5_000 <= age_ms <= max_age_ms
        or abs(age_ms - computed_age_ms) > 2_000
        or computed_age_ms > max_age_ms
    ):
        return False
    try:
        price = float(trade.get("price"))
        size = float(trade.get("size"))
    except (TypeError, ValueError, OverflowError):
        return False
    return price > 0 and size > 0 and price < float("inf") and size < float("inf")


def fetch_summary(base_url: str, symbol: str) -> dict:
    """Fetch one summary, retrying only transient failures with bounded backoff."""
    url = (base_url.rstrip("/") + "/api/v1/research/summary/"
           + quote(symbol, safe="") + f"?interval={TIMEFRAME}&limit={CANDLE_LIMIT}")
    request = Request(url, headers={
        "Accept": "application/json",
        "User-Agent": "CryptoLiveDataNetwork-HourlyResearch/2.0",
    })
    last_error = None
    for attempt in range(1, ATTEMPTS + 1):
        try:
            with urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
                raw = response.read()
            try:
                payload = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise ResearchFetchError(
                    "Research API returned malformed JSON.",
                    attempts=attempt,
                ) from exc
            if not isinstance(payload, dict) or payload.get("report_type") != "market_research_summary":
                raise ResearchFetchError("Research API returned an unexpected report schema.", attempts=attempt)
            request_info = payload.get("request")
            candle_window = payload.get("candle_window")
            analysis = payload.get("technical_analysis")
            quality = payload.get("data_quality")
            if not isinstance(request_info, dict) or request_info.get("symbol") != symbol:
                raise ResearchFetchError("Research API returned a different or missing market symbol.", attempts=attempt)
            if request_info.get("timeframe") != TIMEFRAME or request_info.get("requested_candles") != CANDLE_LIMIT:
                raise ResearchFetchError("Research API returned a different timeframe or candle coverage.", attempts=attempt)
            if not isinstance(candle_window, dict) or not isinstance(analysis, dict) or not isinstance(quality, dict):
                raise ResearchFetchError("Research API response is missing candle, analysis, or quality evidence.", attempts=attempt)
            venue = candle_window.get("exchange")
            fallback_used = request_info.get("fallback_used")
            fallback_detail = candle_window.get("fallback")
            if (
                venue not in {"binance", "bybit"}
                or request_info.get("exchange") != venue
                or candle_window.get("symbol") != symbol
                or candle_window.get("timeframe") != TIMEFRAME
                or not isinstance(fallback_used, bool)
                or fallback_used is not (venue == "bybit")
                or not isinstance(fallback_detail, dict)
                or fallback_detail.get("used") is not fallback_used
                or (fallback_used and fallback_detail.get("from") != "binance")
                or (not fallback_used and fallback_detail.get("from") is not None)
            ):
                raise ResearchFetchError("Research API returned inconsistent market identity, venue, or fallback provenance.", attempts=attempt)
            candle_count = candle_window.get("candle_count")
            analysis_count = candle_window.get("analysis_candle_count")
            indicator_count = analysis.get("candle_count")
            if (
                isinstance(candle_count, bool) or not isinstance(candle_count, int) or candle_count < CANDLE_LIMIT
                or isinstance(analysis_count, bool) or not isinstance(analysis_count, int)
                or analysis_count < CANDLE_LIMIT - 1 or analysis_count > candle_count
                or isinstance(indicator_count, bool) or not isinstance(indicator_count, int)
                or indicator_count != analysis_count
                or candle_window.get("completed_candles_only") is not True
            ):
                raise ResearchFetchError("Research API returned incomplete candle coverage or a mismatched indicator sample.", attempts=attempt)
            if parse_utc_time(candle_window.get("latest_completed_candle_close_time")) is None:
                raise ResearchFetchError("Research API omitted the latest completed candle close timestamp.", attempts=attempt)
            candle_age_ms = candle_window.get("latest_completed_candle_age_ms")
            if (
                isinstance(candle_age_ms, bool) or not isinstance(candle_age_ms, int)
                or not -5_000 <= candle_age_ms <= 3_615_000
            ):
                raise ResearchFetchError("Research API returned a stale or future-dated completed candle.", attempts=attempt)
            if venue == "binance":
                if (
                    candle_window.get("completion_time_reference") != "exchange_server_time"
                    or parse_utc_time(candle_window.get("completion_time_timestamp")) is None
                ):
                    raise ResearchFetchError("Binance candle finality lacks exchange server-time provenance.", attempts=attempt)
            else:
                source_ms = candle_window.get("source_timestamp_ms")
                source_age = candle_window.get("source_age_ms")
                if (
                    isinstance(source_ms, bool) or not isinstance(source_ms, int)
                    or parse_utc_time(candle_window.get("source_timestamp")) is None
                    or isinstance(source_age, bool) or not isinstance(source_age, int)
                    or not -5_000 <= source_age <= 30_000
                ):
                    raise ResearchFetchError("Bybit candle response lacks fresh exchange server-time provenance.", attempts=attempt)
            if not isinstance(quality.get("recent_trade_live_verified"), bool):
                raise ResearchFetchError("Research API omitted the recent-trade verification status.", attempts=attempt)
            if quality.get("recent_trade_live_verified") is True and not _verified_recent_trade(payload, symbol):
                raise ResearchFetchError("API claimed a fresh trade without same-venue event-time evidence.", attempts=attempt)
            return payload
        except HTTPError as exc:
            retry_after = exc.headers.get("Retry-After") if exc.headers else None
            body = _decode_error_body(exc)
            retryable = exc.code in RETRYABLE_HTTP_STATUSES
            message = f"Research API returned HTTP {exc.code}."
            last_error = ResearchFetchError(
                message, http_status=exc.code, retry_after=retry_after,
                response_body=body, retryable=retryable, attempts=attempt,
            )
            if not retryable or attempt >= ATTEMPTS:
                break
            delay = _retry_delay(attempt, retry_after)
            if delay is None:
                break
            time.sleep(delay)
        except (URLError, TimeoutError, OSError) as exc:
            last_error = ResearchFetchError(
                f"{type(exc).__name__}: {exc}", retryable=True, attempts=attempt,
            )
            if attempt >= ATTEMPTS:
                break
            time.sleep(_retry_delay(attempt, None))
        except ResearchFetchError as exc:
            # Schema/identity failures are permanent until the API response changes.
            last_error = exc
            break
    if last_error is not None:
        raise last_error
    raise ResearchFetchError("Research request failed without an upstream response.")


def build_snapshot(results: list[dict], errors: list[dict], generated_at: str,
                   started_at: str | None = None,
                   previous_successful_scan_at: str | None = None,
                   previous_complete_scan_at: str | None = None) -> dict:
    """Build an honest report; complete requires all five same-venue fresh trades."""
    requested_symbols = set(SYMBOLS)
    normalized_results = []
    successful_symbols = set()
    for item in results:
        request_info = item.get("request") if isinstance(item, dict) else None
        symbol = request_info.get("symbol") if isinstance(request_info, dict) else None
        if symbol in requested_symbols and symbol not in successful_symbols:
            report = {
                **item,
                "data_status": "fresh" if _verified_recent_trade(item, symbol) else "stale_or_unverified",
            }
            normalized_results.append(report)
            successful_symbols.add(symbol)
    scanned_symbols = successful_symbols
    # Keep exactly one failure record for each requested symbol without a
    # validated candle report. A stray/duplicate error must not contradict a
    # successful result or inflate the displayed failure count.
    normalized_errors = []
    recorded_failures = set()
    for error in errors:
        if not isinstance(error, dict):
            continue
        symbol = error.get("symbol")
        if symbol in requested_symbols and symbol not in scanned_symbols and symbol not in recorded_failures:
            normalized_errors.append(error)
            recorded_failures.add(symbol)
    for missing_symbol in sorted(requested_symbols - scanned_symbols - recorded_failures):
        normalized_errors.append({
            "symbol": missing_symbol,
            "error": "No valid research report was produced for this requested symbol.",
            "data_status": "unavailable",
            "failure_class": "missing_result",
            "retryable": False,
        })
    requested = len(SYMBOLS)
    scanned = len(scanned_symbols)
    failed = len(requested_symbols - scanned_symbols)
    fresh_verified = sum(1 for item in normalized_results if item["data_status"] == "fresh")
    unverified_freshness = scanned - fresh_verified
    if scanned == requested and failed == 0 and fresh_verified == requested:
        status = "completed"
    elif scanned:
        status = "partial"
    else:
        status = "unavailable"
    sources = sorted({
        str(item.get("candle_window", {}).get("exchange"))
        for item in normalized_results
        if item.get("candle_window", {}).get("exchange")
    })
    fallback_count = sum(
        1 for item in normalized_results if item.get("request", {}).get("fallback_used") is True
    )
    return {
        "schema_version": "1.2",
        "report_type": "hourly_market_research",
        "status": status,
        "data_status": "fresh" if status == "completed" else "partial_or_unavailable",
        "started_at": started_at or generated_at,
        "generated_at": generated_at,
        "last_attempted_at": generated_at,
        "last_successful_scan_at": generated_at if scanned else previous_successful_scan_at,
        "last_complete_scan_at": generated_at if status == "completed" else previous_complete_scan_at,
        "last_successful_fresh_scan_at": generated_at if status == "completed" else previous_complete_scan_at,
        "scheduled_interval_hours": 1,
        "source": "Crypto Live Data Network research API; actual venue recorded per symbol",
        "sources": sources,
        "coverage": list(SYMBOLS),
        "timeframe": TIMEFRAME,
        "requested_candles": CANDLE_LIMIT,
        "scan_counts": {
            "symbols_requested": requested,
            "symbols_scanned_successfully": scanned,
            "symbols_failed": failed,
            "symbols_with_verified_recent_trade": fresh_verified,
            "symbols_with_unverified_freshness": unverified_freshness,
            "fallback_symbols": fallback_count,
        },
        "reports": normalized_results,
        "errors": normalized_errors,
        "freshness_warnings": [
            {
                "symbol": item.get("request", {}).get("symbol"),
                "data_status": "stale_or_unverified",
                "reason": item.get("data_quality", {}).get("recent_trade_error")
                or "No verified fresh same-venue event-time observation was returned.",
            }
            for item in normalized_results if item["data_status"] != "fresh"
        ],
        "limitations": [
            "Coverage is limited to the five named USDT pairs; it is not a scan of every listed cryptocurrency.",
            "Candle retrieval success and recent-trade freshness are separate; stale/unverified events prevent a completed report.",
            "Fresh trade evidence must match the candle venue and symbol and include exchange event-time metadata.",
            "Indicators describe historical OHLCV candles and are not predictions or trading instructions.",
            "The hourly GitHub Actions schedule may be delayed or skipped by GitHub runner availability.",
        ],
    }


def _history_entry(snapshot: dict) -> dict:
    counts = snapshot.get("scan_counts", {})
    return {
        "generated_at": snapshot["generated_at"],
        "status": snapshot["status"],
        "symbols_completed": counts.get("symbols_scanned_successfully", len(snapshot["reports"])),
        "symbols_failed": counts.get("symbols_failed", len(snapshot["errors"])),
        "symbols_with_verified_recent_trade": counts.get("symbols_with_verified_recent_trade", 0),
        "symbols_with_unverified_freshness": counts.get("symbols_with_unverified_freshness", 0),
        "fallback_symbols": counts.get("fallback_symbols", 0),
        "symbols": [
            {
                "symbol": item.get("request", {}).get("symbol"),
                "exchange": item.get("candle_window", {}).get("exchange"),
                "latest_close": item.get("technical_analysis", {}).get("latest_close"),
                "trend": item.get("technical_analysis", {}).get("trend"),
                "rsi_14": item.get("technical_analysis", {}).get("rsi_14"),
                "recent_trade_live_verified": item.get("data_quality", {}).get("recent_trade_live_verified", False),
                "data_status": item.get("data_status", "stale_or_unverified"),
            }
            for item in snapshot["reports"]
        ],
    }


def publish(snapshot: dict, output_dir: Path) -> None:
    """Write latest.json and a bounded 24-run history file."""
    output_dir.mkdir(parents=True, exist_ok=True)
    latest_path = output_dir / "latest.json"
    last_successful_path = output_dir / "last-successful.json"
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
    latest_path.write_text(json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    history_path.write_text(json.dumps(history, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    # Preserve the last fully successful five-symbol snapshot across outages.
    if snapshot["status"] == "completed":
        last_successful_path.write_text(
            json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )


def _read_json_object(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return {}
    return value if isinstance(value, dict) else {}


def _latest_timestamp(values: list[str | None]) -> str | None:
    valid = []
    for value in values:
        parsed = parse_utc_time(value)
        if parsed is not None:
            valid.append((parsed, value))
    return max(valid, key=lambda item: item[0])[1] if valid else None


def previous_success_timestamps(output_dir: Path) -> tuple[str | None, str | None]:
    """Recover last scan/complete times from prior latest, history and last-good files."""
    latest = _read_json_object(output_dir / "latest.json")
    history_file = _read_json_object(output_dir / "history.json")
    last_good = _read_json_object(output_dir / "last-successful.json")
    history = history_file.get("reports")
    if not isinstance(history, list):
        history = []

    successful_scan_candidates = [
        latest.get("last_successful_scan_at"),
        last_good.get("generated_at") if last_good.get("status") == "completed" else None,
    ]
    complete_scan_candidates = [
        latest.get("last_complete_scan_at"),
        latest.get("last_successful_fresh_scan_at"),
        last_good.get("last_complete_scan_at"),
        last_good.get("last_successful_fresh_scan_at"),
    ]
    latest_counts = latest.get("scan_counts")
    if (
        isinstance(latest_counts, dict)
        and isinstance(latest_counts.get("symbols_scanned_successfully"), int)
        and not isinstance(latest_counts.get("symbols_scanned_successfully"), bool)
        and latest_counts["symbols_scanned_successfully"] > 0
    ):
        successful_scan_candidates.append(latest.get("generated_at"))
    if latest.get("status") == "completed":
        complete_scan_candidates.append(latest.get("generated_at"))
    if last_good.get("status") == "completed":
        complete_scan_candidates.append(last_good.get("generated_at"))

    for entry in history:
        if not isinstance(entry, dict):
            continue
        generated_at = entry.get("generated_at")
        completed_symbols = entry.get("symbols_completed")
        if (
            isinstance(completed_symbols, int)
            and not isinstance(completed_symbols, bool)
            and completed_symbols > 0
        ):
            successful_scan_candidates.append(generated_at)
        if entry.get("status") == "completed":
            complete_scan_candidates.append(generated_at)

    return (
        _latest_timestamp(successful_scan_candidates),
        _latest_timestamp(complete_scan_candidates),
    )


def run(base_url: str, output_dir: Path) -> dict:
    started_at = utc_now().isoformat()
    previous_scan_at, previous_complete_at = previous_success_timestamps(output_dir)
    results, errors = [], []
    for symbol in SYMBOLS:
        try:
            results.append(fetch_summary(base_url, symbol))
        except ResearchFetchError as exc:
            errors.append(exc.as_dict(symbol))
        except Exception as exc:
            errors.append({
                "symbol": symbol, "error": f"{type(exc).__name__}: {exc}",
                "data_status": "unavailable", "retryable": False,
            })
    generated_at = utc_now().isoformat()
    snapshot = build_snapshot(
        results, errors, generated_at, started_at,
        previous_successful_scan_at=previous_scan_at,
        previous_complete_scan_at=previous_complete_at,
    )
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
        **snapshot["scan_counts"],
    }))
    # A failed scan is still a valid diagnostic artifact; let Actions publish it.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
