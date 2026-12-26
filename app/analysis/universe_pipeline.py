"""End-to-end technical screening for a prefiltered venue-liquidity shortlist.

The caller owns provider access and supplies a candle-fetch callback. This module
keeps candidate selection bounded, validates every 15m/1h/4h/1d bundle through the
strict technical analyzer, and never emits a trade signal.
"""
from __future__ import annotations

import math
from typing import Any, Callable, Iterable

from app.analysis.universe_batch import analyze_ranked_shortlist
from app.analysis.universe_technical import TIMEFRAMES, analyze_universe_candidate


def _positive_finite(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return parsed if math.isfinite(parsed) and parsed > 0 else None


def analyze_liquidity_shortlist(
    candidates: Iterable[dict],
    fetch_timeframes: Callable[[str], list[dict]],
    *,
    max_candidates: int = 500,
    max_workers: int = 2,
    min_quote_volume: float = 1_000_000.0,
    benchmark_timeframes: list[dict] | None = None,
    completed_results: list[dict] | None = None,
    progress_callback: Callable[[list[dict], list[dict]], None] | None = None,
) -> dict:
    """Run strict multi-timeframe technical screening on the most liquid pairs.

    Initial selection is by venue quote volume (not a predictive score). The
    resulting technical scores are re-sorted for research display. Any missing,
    stale, mixed-venue or malformed timeframe remains HOLD and ineligible.
    """
    if not callable(fetch_timeframes):
        raise ValueError("fetch_timeframes must be callable")
    if isinstance(max_candidates, bool) or not isinstance(max_candidates, int) or not 1 <= max_candidates <= 500:
        raise ValueError("max_candidates must be between 1 and 500")
    if isinstance(max_workers, bool) or not isinstance(max_workers, int) or not 1 <= max_workers <= 2:
        raise ValueError("max_workers must be between 1 and 2")
    minimum = _positive_finite(min_quote_volume)
    if minimum is None:
        raise ValueError("min_quote_volume must be positive and finite.")

    prepared = []
    for candidate in list(candidates or []):
        if not isinstance(candidate, dict):
            prepared.append(candidate)
            continue
        row = dict(candidate)
        # The first-stage ranking is explicitly venue quote liquidity only.
        row["ranking_score"] = 0.0 if row.get("quote_volume_24h") is None else _positive_finite(row.get("quote_volume_24h"))
        prepared.append(row)
    # Deduplication in the batch runner keeps the first identity; sort first so
    # duplicate venue symbols retain the highest-liquidity observation.
    prepared.sort(
        key=lambda row: (
            not isinstance(row, dict) or _positive_finite(row.get("ranking_score")) is None,
            -(_positive_finite(row.get("ranking_score")) or 0.0) if isinstance(row, dict) else 0.0,
            str(row.get("symbol") or "").strip().upper() if isinstance(row, dict) else "",
        )
    )

    def analyze_one(candidate: dict) -> dict:
        symbol = str(candidate.get("symbol") or "").strip().upper()
        if not symbol:
            raise ValueError("Candidate is missing a venue-native symbol.")
        timeframe_rows = fetch_timeframes(symbol)
        if not isinstance(timeframe_rows, list):
            raise ValueError("Candle fetch callback must return a list of timeframe rows.")
        technical = analyze_universe_candidate(
            symbol,
            timeframe_rows,
            asset={
                "id": candidate.get("asset_id"),
                "name": candidate.get("name"),
                "symbol": candidate.get("base_asset"),
            },
            quote_volume_24h=candidate.get("quote_volume_24h"),
            benchmark_timeframes=benchmark_timeframes,
            min_quote_volume=minimum,
        )
        return {
            "symbol": symbol,
            "asset_id": candidate.get("asset_id"),
            "name": candidate.get("name"),
            "base_asset": candidate.get("base_asset"),
            "venue": candidate.get("venue"),
            "quote_asset": candidate.get("quote_asset"),
            "liquidity_rank": candidate.get("liquidity_rank"),
            "quote_volume_24h": candidate.get("quote_volume_24h"),
            "ticker_snapshot_received_at": candidate.get("ticker_snapshot_received_at"),
            "technical_analysis": technical,
            "ranking_score": technical.get("ranking_score"),
            "signal": "HOLD",
            "signal_eligible": False,
        }

    batch = analyze_ranked_shortlist(
        prepared,
        analyze_one,
        max_candidates=max_candidates,
        max_workers=max_workers,
        completed_results=completed_results,
        progress_callback=progress_callback,
    )
    def technical_sort_key(row: dict) -> tuple:
        score = _positive_finite(row.get("ranking_score"))
        return (score is None, -(score or 0.0), str(row.get("symbol") or ""))
    batch["results"].sort(key=technical_sort_key)
    if batch["accounting"].get("truncated_candidates", 0) > 0:
        batch["status"] = "partial"
    batch["report_type"] = "universe_technical_screen"
    batch["selection_method"] = "highest_venue_quote_volume_then_technical_research_score"
    batch["timeframes_required"] = list(TIMEFRAMES)
    batch["accounting"]["signal_count"] = 0
    batch["limitations"] = [
        "The initial shortlist is ranked by venue-reported 24-hour quote volume, not expected return.",
        "Technical ranking scores are heuristic research weights, not probabilities or forecasts.",
        "Every result remains HOLD and signal-ineligible; this stage does not perform final same-venue recent-trade verification.",
        "No orders are created or submitted.",
        "Processing is synchronous and in-process; a process restart can interrupt work and results are not persisted.",
    ]
    return batch
