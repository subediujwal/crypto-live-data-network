"""Dynamic Binance Spot USDT market-universe validation.

Exchange metadata is eligibility evidence only; it does not establish price or
trade freshness. All filtering is venue-native and deliberately deterministic.
"""
from __future__ import annotations

import re
from typing import Any

_SYMBOL_RE = re.compile(r"^[A-Z0-9]{5,30}$")
_LEVERAGED_SUFFIXES = ("UP", "DOWN", "BULL", "BEAR")


def build_binance_spot_usdt_universe(exchange_info: dict[str, Any]) -> dict[str, Any]:
    """Validate Binance exchangeInfo and return eligible symbols plus exclusions.

    Duplicate symbols are excluded rather than silently deduplicated. A market is
    eligible only when Binance reports TRADING, USDT quote asset, and explicit
    Spot-trading permission. Known leveraged-token suffixes are excluded.
    """
    if not isinstance(exchange_info, dict):
        raise ValueError("Binance exchange-info payload must be an object.")
    rows = exchange_info.get("symbols")
    if not isinstance(rows, list):
        raise ValueError("Binance exchange-info payload must contain a symbols array.")

    eligible: list[dict[str, str]] = []
    excluded: list[dict[str, str]] = []
    seen: set[str] = set()

    for row in rows:
        if not isinstance(row, dict):
            excluded.append({"symbol": "", "reason": "malformed_symbol_record"})
            continue
        raw_symbol = row.get("symbol")
        symbol = raw_symbol.strip().upper() if isinstance(raw_symbol, str) else ""
        if not _SYMBOL_RE.fullmatch(symbol):
            excluded.append({"symbol": symbol, "reason": "invalid_symbol"})
            continue
        if symbol in seen:
            excluded.append({"symbol": symbol, "reason": "duplicate_symbol"})
            continue
        seen.add(symbol)

        if row.get("status") != "TRADING":
            excluded.append({"symbol": symbol, "reason": "not_trading"})
            continue
        if row.get("quoteAsset") != "USDT":
            excluded.append({"symbol": symbol, "reason": "not_usdt_quoted"})
            continue
        if row.get("isSpotTradingAllowed") is not True:
            excluded.append({"symbol": symbol, "reason": "spot_trading_not_permitted"})
            continue

        base_asset = row.get("baseAsset")
        if not isinstance(base_asset, str) or not base_asset.strip():
            excluded.append({"symbol": symbol, "reason": "missing_base_asset"})
            continue
        normalized_base = base_asset.strip().upper()
        if normalized_base.endswith(_LEVERAGED_SUFFIXES):
            excluded.append({"symbol": symbol, "reason": "leveraged_token_suffix"})
            continue

        eligible.append({
            "symbol": symbol,
            "base_asset": normalized_base,
            "quote_asset": "USDT",
            "status": "TRADING",
        })

    eligible.sort(key=lambda item: item["symbol"])
    excluded.sort(key=lambda item: (item["symbol"], item["reason"]))
    return {
        "schema_version": "1.0",
        "exchange": "binance",
        "market_type": "spot",
        "quote_asset": "USDT",
        "data_status": "universe_discovered",
        "live_verified": False,
        "eligible_count": len(eligible),
        "excluded_count": len(excluded),
        "eligible_symbols": eligible,
        "excluded_symbols": excluded,
        "limitations": [
            "Exchange metadata establishes listing and Spot permission only; it is not price or trade-freshness evidence.",
            "The universe is a point-in-time discovery result and must be refreshed; it is not a hard-coded coin list.",
            "Leveraged-token base assets ending in UP, DOWN, BULL or BEAR are excluded by naming convention.",
        ],
    }
