"""Pure quality-gated signal pipeline for Binance USD-M candle scan reports.

This composes the existing Futures candle scanner, candle-quality validator,
quantitative indicators and versioned multi-timeframe eligibility rules.
It does not fetch data, create orders, or claim public redistribution permission.
"""
from __future__ import annotations

from typing import Any
from datetime import datetime, timezone

from app.analysis.futures_candle_quality import INTERVAL_MS, validate_futures_candle_section
from app.analysis.futures_quant_indicators import compute_futures_indicators
from app.analysis.futures_signal_eligibility import RULESET_VERSION, evaluate_futures_research_signal

INTERVALS = ("15m", "1h", "4h")
DEFAULT_MIN_CANDLES = 35


def _unavailable(reason: str) -> dict:
    return {
        "signal": "WAIT",
        "signal_eligible": False,
        "status": "unavailable",
        "reasons": [reason],
        "trading_enabled": False,
        "orders_created": False,
    }


def _valid_scan_envelope(report: Any) -> tuple[bool, str | None]:
    if not isinstance(report, dict):
        return False, "scan_report_must_be_object"
    if report.get("exchange") != "binance_futures" or report.get("contract_type") != "USD-M perpetual":
        return False, "scan_report_is_not_binance_usdm_perpetual"
    if report.get("status") not in ("complete", "partial"):
        return False, "scan_report_not_available"
    sections = report.get("sections")
    if not isinstance(sections, dict):
        return False, "scan_sections_missing"
    for name in ("server_time", "exchange_info", "tickers_24h"):
        section = sections.get(name)
        if not isinstance(section, dict) or section.get("status") != "available":
            return False, f"{name}_not_available"
    if not isinstance(report.get("results"), list):
        return False, "scan_results_not_list"
    return True, None


def build_usdm_futures_signal_report(
    scan_report: dict,
    *,
    benchmark_symbol: str = "BTCUSDT",
    min_candles: int = DEFAULT_MIN_CANDLES,
    now_ms: int | None = None,
) -> dict:
    """Build research-only BUY/SELL/WAIT results from a completed candle scan.

    The benchmark must be present and independently quality-valid on every
    timeframe. Every symbol/timeframe section is independently validated.
    """
    if isinstance(min_candles, bool) or not isinstance(min_candles, int) or not 35 <= min_candles <= 499:
        raise ValueError("min_candles must be an integer from 35 through 499")
    if now_ms is None:
        now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    if isinstance(now_ms, bool) or not isinstance(now_ms, int) or now_ms <= 0:
        raise ValueError("now_ms must be a positive integer")
    normalized_benchmark = str(benchmark_symbol or "").strip().upper()
    if not normalized_benchmark:
        raise ValueError("benchmark_symbol is required")

    valid, reason = _valid_scan_envelope(scan_report)
    if not valid:
        return {
            "schema_version": "1.0",
            "research_type": "binance_usdm_futures_signal_scan",
            "status": "unavailable",
            "live_verified": False,
            "trading_enabled": False,
            "orders_created": False,
            "results": [],
            "coverage": {"symbols_received": 0, "signals_buy": 0, "signals_sell": 0,
                         "signals_wait": 0, "unavailable": 0},
            "error": reason,
        }

    source_results = scan_report["results"]
    benchmark_rows = next(
        (row for row in source_results
         if isinstance(row, dict) and str(row.get("symbol", "")).upper() == normalized_benchmark),
        None,
    )
    benchmark_quality: dict[str, dict] = {}
    benchmark_candles: dict[str, list[dict] | None] = {}
    for interval in INTERVALS:
        section = (
            benchmark_rows.get("candles", {}).get(interval)
            if isinstance(benchmark_rows, dict) and isinstance(benchmark_rows.get("candles"), dict)
            else None
        )
        if not isinstance(section, dict):
            benchmark_quality[interval] = {"status": "unavailable", "reasons": ["benchmark_section_missing"]}
            benchmark_candles[interval] = None
            continue
        quality = validate_futures_candle_section(section, interval, min_candles=min_candles, now_ms=now_ms)
        benchmark_quality[interval] = quality
        benchmark_candles[interval] = section.get("data") if quality.get("status") == "valid" else None

    results = []
    timeframe_coverage = {interval: {"valid": 0, "invalid": 0, "missing": 0} for interval in INTERVALS}
    for row in source_results:
        if not isinstance(row, dict):
            continue
        symbol = str(row.get("symbol", "")).strip().upper()
        if not symbol:
            continue
        candle_sections = row.get("candles") if isinstance(row.get("candles"), dict) else {}
        timeframes = {}
        for interval in INTERVALS:
            section = candle_sections.get(interval)
            if not isinstance(section, dict):
                timeframe_coverage[interval]["missing"] += 1
                timeframes[interval] = {
                    "close_time_ms": None,
                    "quality_report": {"status": "unavailable", "reasons": ["candle_section_missing"]},
                    "indicators": {"status": "unavailable", "reason": "candle_section_missing"},
                }
                continue

            quality = validate_futures_candle_section(section, interval, min_candles=min_candles, now_ms=now_ms)
            if quality.get("status") == "valid":
                timeframe_coverage[interval]["valid"] += 1
            else:
                timeframe_coverage[interval]["invalid"] += 1

            candles = section.get("data") if isinstance(section.get("data"), list) else []
            btc_rows = benchmark_candles.get(interval)
            btc_quality = benchmark_quality.get(interval)
            indicators = compute_futures_indicators(
                candles,
                quality,
                btc_candles=btc_rows,
                btc_quality_report=btc_quality,
            )
            close_time = candles[-1].get("close_time_ms") if candles and isinstance(candles[-1], dict) else None
            timeframes[interval] = {
                "close_time_ms": close_time,
                "quality_report": quality,
                "indicators": indicators,
                "freshness": {
                    "source_timestamp": section.get("source_timestamp"),
                    "received_at": section.get("received_at"),
                    "age_ms": quality.get("latest_candle_age_ms"),
                    "status": section.get("freshness", {}).get("status")
                    if isinstance(section.get("freshness"), dict) else "unavailable",
                },
            }

        signal = evaluate_futures_research_signal(
            timeframes, symbol=symbol, benchmark_symbol=normalized_benchmark
        )
        expiry_candidates = [
            timeframe["close_time_ms"] + INTERVAL_MS[interval] * 2
            for interval, timeframe in timeframes.items()
            if isinstance(timeframe, dict)
            and isinstance(timeframe.get("close_time_ms"), int)
            and not isinstance(timeframe.get("close_time_ms"), bool)
        ]
        valid_until_ms = min(expiry_candidates) if len(expiry_candidates) == len(INTERVALS) else None
        results.append({
            "symbol": symbol,
            "valid_until_ms": valid_until_ms,
            "liquidity_rank": row.get("liquidity_rank"),
            "quote_volume_24h": row.get("quote_volume_24h"),
            "signal": signal.get("signal", "WAIT"),
            "signal_status": signal.get("status", "unavailable"),
            "signal_eligible": signal.get("signal_eligible", False),
            "ruleset_version": signal.get("ruleset_version"),
            "reasons": signal.get("reasons", []),
            "evidence": signal.get("evidence"),
            "benchmark_comparison": signal.get("benchmark_comparison"),
            "timeframes": timeframes,
            "trading_enabled": False,
            "orders_created": False,
        })

    usable_results = sum(item["signal_status"] in ("candidate", "wait") for item in results)
    unavailable_results = sum(item["signal_status"] == "unavailable" for item in results)
    pipeline_status = (
        "complete" if scan_report.get("status") == "complete" and results and unavailable_results == 0
        else "partial" if usable_results > 0
        else "unavailable"
    )
    counts = {
        "symbols_received": len(results),
        "signals_buy": sum(item["signal"] == "BUY" for item in results),
        "signals_sell": sum(item["signal"] == "SELL" for item in results),
        "signals_wait": sum(item["signal"] == "WAIT" and item["signal_status"] == "wait" for item in results),
        "unavailable": unavailable_results,
        "usable_symbols": usable_results,
        "benchmark_symbol": normalized_benchmark,
        "benchmark_timeframes_valid": sum(item.get("status") == "valid" for item in benchmark_quality.values()),
    }
    return {
        "schema_version": "1.0",
        "research_type": "binance_usdm_futures_signal_scan",
        "exchange": "binance_futures",
        "contract_type": "USD-M perpetual",
        "source": scan_report.get("source"),
        "generated_at": scan_report.get("generated_at"),
        "freshness_checked_at_ms": now_ms,
        "status": pipeline_status,
        "live_verified": False,
        "trading_enabled": False,
        "orders_created": False,
        "ruleset_version": RULESET_VERSION,
        "benchmark": {
            "symbol": normalized_benchmark,
            "timeframes": benchmark_quality,
        },
        "coverage": {
            **counts,
            "timeframes": timeframe_coverage,
        },
        "results": results,
        "limitations": [
            "Research-only deterministic labels; no order, entry, stop, target, leverage or sizing instructions are emitted.",
            "A directional result requires independently valid asset and BTC benchmark candle-quality reports for 15m, 1h and 4h.",
            "The ruleset is provisional and has not been validated for profitability.",
            "The upstream scanner's live_verified flag remains false; mocked data or successful unit tests do not prove live provider access.",
            "This pipeline is exposed only through the explicitly gated private USD-M Futures scan job route; that route does not grant public display, redistribution or AI-processing rights.",
        ],
    }
