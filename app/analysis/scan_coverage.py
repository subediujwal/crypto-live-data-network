"""Measured funnel coverage for the global market-universe scanner."""

from __future__ import annotations

from datetime import datetime


def _count(value):
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return None
    return value


def _stage(count, *, source, method, measured_at, **metadata):
    return {
        "count": _count(count),
        "source": source,
        "method": method,
        "measured_at": measured_at if isinstance(measured_at, str) and measured_at else None,
        **metadata,
    }


def _complete_candle_result(row):
    technical = row.get("technical_analysis") if isinstance(row, dict) else None
    timeframes = technical.get("timeframes") if isinstance(technical, dict) else None
    if not isinstance(timeframes, dict):
        return False
    for interval in ("15m", "1h", "4h", "1d"):
        item = timeframes.get(interval)
        if not isinstance(item, dict):
            return False
        if item.get("status") != "validated":
            return False
        count = item.get("candle_count")
        if isinstance(count, bool) or not isinstance(count, int) or count < 200:
            return False
    return True


def _successful_analysis(row):
    technical = row.get("technical_analysis") if isinstance(row, dict) else None
    return (
        _complete_candle_result(row)
        and isinstance(technical, dict)
        and technical.get("status") in ("ranked", "hold_no_alignment", "hold_data_quality")
    )


def _passed_final_verification(row):
    report = row.get("final_verification") if isinstance(row, dict) else None
    if not isinstance(report, dict):
        return False
    signal = report.get("signal")
    direction = "bullish" if signal == "BUY" else "bearish" if signal == "SELL" else None
    market = report.get("current_market")
    scenarios = report.get("scenarios")
    reasons = (report.get("data_quality") or {}).get("reasons")
    return bool(
        direction
        and report.get("research_status") == "conditional_scenario"
        and report.get("fresh_candle_refetch_complete") is True
        and isinstance(market, dict)
        and market.get("live_verified") is True
        and report.get("execution_enabled") is False
        and report.get("is_trading_signal") is False
        and isinstance(scenarios, dict)
        and isinstance(scenarios.get(direction), dict)
        and isinstance(reasons, list)
        and not reasons
    )


def _eligible_setup(row):
    report = row.get("final_verification") if isinstance(row, dict) else None
    return _passed_final_verification(row) and report.get("signal_eligible") is True


def _duration_ms(started_at, completed_at):
    if not isinstance(started_at, str) or not isinstance(completed_at, str):
        return None
    try:
        start = datetime.fromisoformat(started_at.replace("Z", "+00:00"))
        end = datetime.fromisoformat(completed_at.replace("Z", "+00:00"))
    except ValueError:
        return None
    if start.utcoffset() is None or end.utcoffset() is None or end < start:
        return None
    return int((end - start).total_seconds() * 1000)


def build_scan_coverage(
    scan: dict,
    *,
    deep: dict | None = None,
    decision: dict | None = None,
    requested_limit: int | None = None,
    min_quote_volume: float | None = None,
    min_market_cap_usd: float | None = None,
    completed_at: str | None = None,
    job_id: str | None = None,
) -> dict:
    """Build the nine-stage measured funnel; unmeasured stages remain null."""
    scan = scan if isinstance(scan, dict) else {}
    pair_universe = scan.get("binance_pair_universe") if isinstance(scan.get("binance_pair_universe"), dict) else {}
    venue = scan.get("venue_snapshot") if isinstance(scan.get("venue_snapshot"), dict) else {}
    quote = scan.get("quote_asset") or "USDT"
    venue_time = venue.get("received_at")
    scan_started = scan.get("scan_started_at")
    results = deep.get("results") if isinstance(deep, dict) and isinstance(deep.get("results"), list) else []
    deep_finished = deep.get("finished_at") if isinstance(deep, dict) else None
    completed = completed_at or deep_finished or scan.get("scan_completed_at") or venue_time
    started = scan_started or (deep.get("started_at") if isinstance(deep, dict) else None)

    coverage = {
        "1_discovered_market_rows": _stage(
            pair_universe.get("market_rows_received"),
            source="Binance Spot exchangeInfo",
            method="raw exchange market rows returned by the venue metadata snapshot",
            measured_at=venue_time,
        ),
        "2_valid_market_rows": _stage(
            pair_universe.get("valid_market_rows"),
            source="Binance Spot exchangeInfo",
            method="market rows with structurally valid symbol, base asset and quote asset fields",
            measured_at=venue_time,
        ),
        "3_active_spot_quote_markets": _stage(
            pair_universe.get("active_spot_quote_markets"),
            source="Binance Spot exchangeInfo",
            method="TRADING Spot-enabled markets with the requested quote asset and valid base+quote symbol",
            measured_at=venue_time,
            quote_asset=quote,
        ),
        "4_eligible_pairs_discovered": _stage(
            pair_universe.get("eligible_pairs_discovered"),
            source="Binance Spot exchangeInfo",
            method="unique eligible active pairs after stablecoin, leveraged-token and duplicate-symbol exclusions",
            measured_at=venue_time,
        ),
        "5_pairs_included_in_scan": _stage(
            pair_universe.get("pairs_returned"),
            source="Binance Spot exchangeInfo",
            method="eligible pairs included in the bounded scanner universe after the maximum-pair cap",
            measured_at=venue_time,
            max_pairs=10_000,
            discovery_status=pair_universe.get("discovery_status"),
        ),
    }

    later_methods = {
        "6_complete_candles": (
            "Binance Spot OHLCV",
            "unique assets with validated 200 completed candles for each of 15m, 1h, 4h and 1d",
            {"timeframes": ["15m", "1h", "4h", "1d"], "min_candles_per_timeframe": 200},
        ),
        "7_successfully_analyzed": (
            "universe technical analysis pipeline",
            "unique assets with complete timeframe data and a recorded ranked or hold_no_alignment technical result",
            {"analysis_scope": "direct Binance pair-universe analysis in sequential 500-pair batches; maximum 10000 pairs per job"},
        ),
        "8_passed_final_verification": (
            "Binance Spot fresh OHLCV refetch and recent public trade",
            "unique assets passing fresh same-venue candle refetch, event-time trade and conditional scenario checks",
            {"fresh_refetch_required": True, "verification_exchange": "binance_spot"},
        ),
        "9_eligible_research_setups": (
            "final research eligibility gate",
            "unique final-verified setups with signal_eligible exactly true; directional labels alone do not qualify",
            {"eligibility_gate": "signal_eligible_true"},
        ),
    }
    if deep is None:
        for key, (source, method, metadata) in later_methods.items():
            coverage[key] = _stage(None, source=source, method="not measured by first-pass scan endpoint: " + method,
                                   measured_at=None, **metadata)
        signals = {key: None for key in ("BUY", "SELL", "HOLD", "NO_TRADE", "INSUFFICIENT_DATA")}
        decision_denominator = 0
        decision_scope = "final decision stage not run"
    else:
        complete = [row for row in results if _complete_candle_result(row)]
        analyzed = [row for row in results if _successful_analysis(row)]
        final_passed = [row for row in results if _passed_final_verification(row)]
        eligible = [row for row in results if _eligible_setup(row)]
        coverage["6_complete_candles"] = _stage(
            len(complete), source=later_methods["6_complete_candles"][0],
            method=later_methods["6_complete_candles"][1], measured_at=deep_finished,
            **later_methods["6_complete_candles"][2],
        )
        coverage["7_successfully_analyzed"] = _stage(
            len(analyzed), source=later_methods["7_successfully_analyzed"][0],
            method=later_methods["7_successfully_analyzed"][1], measured_at=deep_finished,
            **later_methods["7_successfully_analyzed"][2],
        )
        coverage["8_passed_final_verification"] = _stage(
            len(final_passed), source=later_methods["8_passed_final_verification"][0],
            method=later_methods["8_passed_final_verification"][1], measured_at=completed,
            **later_methods["8_passed_final_verification"][2],
        )
        coverage["9_eligible_research_setups"] = _stage(
            len(eligible), source=later_methods["9_eligible_research_setups"][0],
            method=later_methods["9_eligible_research_setups"][1], measured_at=completed,
            **later_methods["9_eligible_research_setups"][2],
        )
        signal = decision.get("signal") if isinstance(decision, dict) else None
        signals = {
            key: (1 if signal == key else 0)
            for key in ("BUY", "SELL", "HOLD", "NO_TRADE", "INSUFFICIENT_DATA")
        }
        decision_denominator = 1 if signal in signals else 0
        decision_scope = "one aggregate decision across up to three final-verification candidates; not one decision per analyzed asset"

    stage_counts = [_count(value.get("count")) for value in coverage.values()]
    previous = None
    for value in stage_counts:
        if value is None:
            continue
        if previous is not None and value > previous:
            raise ValueError("Measured scanner coverage counts are not monotonic.")
        previous = value

    return {
        "scan_id": job_id if isinstance(job_id, str) and job_id else None,
        "state": "job_completed_local_sqlite" if job_id else (
            "synchronous_not_persisted" if deep is not None else "scan_only_not_persisted"
        ),
        "started_at": started,
        "completed_at": completed,
        "provider": "binance_spot",
        "requested_limit": requested_limit,
        "quote_asset": quote,
        "coverage": coverage,
        "signals": signals,
        "decision_denominator": decision_denominator,
        "decision_scope": decision_scope,
        "request_budget": {
            "used": None,
            "limit": None,
            "weight_used": None,
            "weight_limit_per_min": None,
        },
        "duration_ms": _duration_ms(started, completed),
        "limitations": [
            "Unknown or unmeasured stage counts are null, never fabricated as zero.",
            "The signal summary is one aggregate decision, not one decision per analyzed asset.",
            "SQLite-backed job state is durable only when SCAN_JOB_DB_PATH is on an authorized persistent volume; the current Render Free filesystem is ephemeral.",
            "A zero eligible-research count is not evidence that the provider universe has been fully analyzed.",
        ],
    }
