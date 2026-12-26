"""Owner-gated job runner for Binance USD-M Futures research scans.

This module is deliberately not a route. The API layer must additionally
require APP_ACCESS_MODE=private and the same two explicit feature/data-use gates.
"""
from __future__ import annotations

import os
import re
from typing import Any

from app.analysis.binance_futures_candle_scanner import BinanceFuturesCandleScanner
from app.analysis.futures_scan_signal_pipeline import build_usdm_futures_signal_report
from app.exchanges.binance_futures_research import BinanceFuturesResearchAdapter

DEFAULT_MAX_PAIRS = 50
MAX_PAIRS = 100
DEFAULT_CANDLE_LIMIT = 100
MAX_CANDLE_LIMIT = 100
DEFAULT_REQUEST_WEIGHT_BUDGET = 342
MAX_REQUEST_WEIGHT_BUDGET = 1000
DEFAULT_BENCHMARK_SYMBOL = "BTCUSDT"


class FuturesScanJobDisabled(RuntimeError):
    pass


def _enabled(value: str | None) -> bool:
    return str(value or "").strip().lower() == "true"


def usdm_futures_scan_gates_enabled() -> bool:
    """Require private owner mode and explicit written data-use clearance."""
    return (
        os.getenv("APP_ACCESS_MODE", "public").strip().lower() == "private"
        and _enabled(os.getenv("BINANCE_USDM_FUTURES_SCAN_ENABLED"))
        and _enabled(os.getenv("BINANCE_USDM_FUTURES_DATA_USE_CLEARED"))
    )


def _validated_payload(payload: Any) -> dict:
    if not isinstance(payload, dict):
        raise ValueError("Futures scan job payload must be an object.")
    if payload.get("scanner_type") != "binance_usdm_futures":
        raise ValueError("Unsupported scanner_type.")
    max_pairs = payload.get("max_pairs", DEFAULT_MAX_PAIRS)
    candle_limit = payload.get("candle_limit", DEFAULT_CANDLE_LIMIT)
    request_weight_budget = payload.get("request_weight_budget", DEFAULT_REQUEST_WEIGHT_BUDGET)
    benchmark_symbol = str(payload.get("benchmark_symbol", DEFAULT_BENCHMARK_SYMBOL)).strip().upper()
    if isinstance(max_pairs, bool) or not isinstance(max_pairs, int) or not 1 <= max_pairs <= MAX_PAIRS:
        raise ValueError(f"max_pairs must be an integer from 1 through {MAX_PAIRS}.")
    if isinstance(candle_limit, bool) or not isinstance(candle_limit, int) or 35 <= candle_limit <= MAX_CANDLE_LIMIT:
        if isinstance(candle_limit, bool) or not isinstance(candle_limit, int) or not 35 <= candle_limit <= MAX_CANDLE_LIMIT:
            raise ValueError(f"candle_limit must be an integer from 35 through {MAX_CANDLE_LIMIT}.")
    if isinstance(request_weight_budget, bool) or not isinstance(request_weight_budget, int) or not 44 <= request_weight_budget <= MAX_REQUEST_WEIGHT_BUDGET:
        raise ValueError(f"request_weight_budget must be an integer from 44 through {MAX_REQUEST_WEIGHT_BUDGET}.")
    if not re.fullmatch(r"[A-Z0-9]{2,12}USDT", benchmark_symbol):
        raise ValueError("benchmark_symbol must be a valid USDT perpetual symbol.")
    return {
        "scanner_type": "binance_usdm_futures",
        "max_pairs": max_pairs,
        "candle_limit": candle_limit,
        "request_weight_budget": request_weight_budget,
        "benchmark_symbol": benchmark_symbol,
    }


def run_usdm_futures_scan_job(
    payload: dict,
    checkpoint: dict | None,
    checkpoint_callback=None,
    *,
    adapter=None,
) -> dict:
    """Run/resume one private USD-M Futures scan and derive quality-gated signals."""
    if not usdm_futures_scan_gates_enabled():
        raise FuturesScanJobDisabled(
            "USD-M Futures scan is disabled. Require private owner mode, "
            "BINANCE_USDM_FUTURES_SCAN_ENABLED=true and written data-use clearance."
        )
    config = _validated_payload(payload)
    adapter = adapter or BinanceFuturesResearchAdapter()
    scanner = BinanceFuturesCandleScanner(
        adapter,
        request_weight_budget=config["request_weight_budget"],
        max_pairs=config["max_pairs"],
        candle_limit=config["candle_limit"],
    )
    scan_report = scanner.scan(
        checkpoint=checkpoint,
        checkpoint_callback=checkpoint_callback,
    )
    signal_report = build_usdm_futures_signal_report(
        scan_report,
        benchmark_symbol=config["benchmark_symbol"],
        min_candles=35,
    )
    return {
        "scanner_type": "binance_usdm_futures",
        "status": signal_report.get("status", "unavailable"),
        "generated_at": scan_report.get("generated_at"),
        "scan_status": scan_report.get("status", "unavailable"),
        "signal_status": signal_report.get("status", "unavailable"),
        "scan": scan_report,
        "signals": signal_report,
        "live_verified": False,
        "trading_enabled": False,
        "orders_created": False,
        "data_use_mode": "private_owner_only_after_explicit_clearance",
    }
