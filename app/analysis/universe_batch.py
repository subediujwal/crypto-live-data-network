"""Bounded orchestration for deep-analysis stage of the market-universe scanner.

No provider I/O or trade-signal publication occurs here. The caller supplies
an analysis callback. Work is bounded, deduplicated by venue symbol, and fully
accounted for independently of successes.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from typing import Callable, Iterable, Any
import uuid

MAX_DEEP_ANALYSIS_CANDIDATES = 500
MAX_DEEP_ANALYSIS_WORKERS = 4


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _finite_score(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        score = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if score != score or score in (float("inf"), float("-inf")):
        return None
    return score


def analyze_ranked_shortlist(
    candidates: Iterable[dict],
    analyze_candidate: Callable[[dict], dict],
    *,
    max_candidates: int = MAX_DEEP_ANALYSIS_CANDIDATES,
    max_workers: int = MAX_DEEP_ANALYSIS_WORKERS,
    generated_at: str | None = None,
    completed_results: Iterable[dict] | None = None,
    progress_callback: Callable[[list[dict], list[dict]], None] | None = None,
) -> dict:
    """Deep-analyse highest-ranked unique venue candidates with bounded work.

    Candidates require a venue-native symbol and finite ranking_score. Invalid
    and duplicate rows are counted but never submitted. The callback must return
    a dict for the same symbol; exceptions and identity mismatches are isolated.

    Results are returned in deterministic ranking order, not completion order.
    This function does not persist results and never generates BUY/SELL signals.
    """
    if not callable(analyze_candidate):
        raise ValueError("analyze_candidate must be callable")
    if isinstance(max_candidates, bool) or not isinstance(max_candidates, int) or not 1 <= max_candidates <= MAX_DEEP_ANALYSIS_CANDIDATES:
        raise ValueError(f"max_candidates must be between 1 and {MAX_DEEP_ANALYSIS_CANDIDATES}")
    if isinstance(max_workers, bool) or not isinstance(max_workers, int) or not 1 <= max_workers <= MAX_DEEP_ANALYSIS_WORKERS:
        raise ValueError(f"max_workers must be between 1 and {MAX_DEEP_ANALYSIS_WORKERS}")

    started_at = generated_at or _utc_now()
    raw = list(candidates or [])
    valid: list[tuple[float, str, dict]] = []
    invalid_rows = 0
    duplicate_symbols = 0
    seen: set[str] = set()

    for row in raw:
        if not isinstance(row, dict):
            invalid_rows += 1
            continue
        symbol = str(row.get("symbol") or "").strip().upper()
        score = _finite_score(row.get("ranking_score"))
        if not symbol or score is None:
            invalid_rows += 1
            continue
        if symbol in seen:
            duplicate_symbols += 1
            continue
        seen.add(symbol)
        valid.append((score, symbol, row))

    valid.sort(key=lambda item: (-item[0], item[1]))
    selected = valid[:max_candidates]
    truncated = max(0, len(valid) - len(selected))
    selected_symbols = {symbol for _, symbol, _ in selected}
    results_by_symbol: dict[str, dict] = {}
    for result in list(completed_results or []):
        if not isinstance(result, dict):
            continue
        symbol = str(result.get("symbol") or "").strip().upper()
        if symbol in selected_symbols:
            results_by_symbol[symbol] = result
    errors: list[dict] = []

    def run_one(item: tuple[float, str, dict]) -> tuple[str, dict | None, str | None]:
        _, symbol, candidate = item
        try:
            result = analyze_candidate(candidate)
            if not isinstance(result, dict):
                return symbol, None, "Analysis callback returned a non-object result."
            returned_symbol = str(result.get("symbol") or "").strip().upper()
            if returned_symbol != symbol:
                return symbol, None, (
                    f"Analysis result identity mismatch: expected {symbol}, "
                    f"received {returned_symbol or 'missing symbol'}."
                )
            return symbol, result, None
        except Exception as exc:
            return symbol, None, f"{type(exc).__name__}: {exc}"

    pending = [item for item in selected if item[1] not in results_by_symbol]
    if pending:
        with ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="universe-deep-analysis") as pool:
            futures = [pool.submit(run_one, item) for item in pending]
            for future in as_completed(futures):
                symbol, result, error = future.result()
                if error:
                    errors.append({"symbol": symbol, "error": error, "status": "failed"})
                else:
                    results_by_symbol[symbol] = result
                if progress_callback is not None:
                    partial = [
                        results_by_symbol[item_symbol]
                        for _, item_symbol, _ in selected
                        if item_symbol in results_by_symbol
                    ]
                    progress_callback(partial, list(errors))

    ordered_results = [
        results_by_symbol[symbol]
        for _, symbol, _ in selected
        if symbol in results_by_symbol
    ]
    return {
        "schema_version": "1.0",
        "report_type": "universe_deep_analysis_batch",
        "scan_id": str(uuid.uuid4()),
        "status": "completed" if not errors else "partial" if ordered_results else "failed",
        "started_at": started_at,
        "finished_at": _utc_now(),
        "accounting": {
            "candidates_received": len(raw),
            "invalid_candidates": invalid_rows,
            "duplicate_symbols": duplicate_symbols,
            "unique_ranked_candidates": len(valid),
            "selected_for_deep_analysis": len(selected),
            "truncated_candidates": truncated,
            "deep_analyses_succeeded": len(ordered_results),
            "deep_analyses_failed": len(errors),
            "signal_count": 0,
        },
        "execution": {
            "max_workers": max_workers,
            "bounded": True,
            "result_order": "ranking_score_desc_then_symbol_asc",
        },
        "results": ordered_results,
        "errors": sorted(errors, key=lambda row: row["symbol"]),
        "limitations": [
            "This is an in-process orchestration primitive; it does not persist jobs or results.",
            "The callback is responsible for source freshness, candle provenance and technical validation.",
            "Deep-analysis results are not trade signals; signal_count is always zero.",
            "Process termination loses in-flight work; durable checkpoints require a persistent store and worker.",
        ],
    }
