"""Pure eligibility and bounded ranking for Binance USD-M perpetual markets.

This module performs no I/O and never creates a directional trading signal.
The caller must fetch exchangeInfo, 24-hour tickers and Binance server time
through the dedicated Futures adapter, then pass the unmodified observations
here. Missing or stale ticker data remains visible in coverage accounting.
"""
from __future__ import annotations

import math
import re
from typing import Any, Iterable

STABLECOIN_BASE_ASSETS = frozenset({
    "USDT", "USDC", "BUSD", "FDUSD", "TUSD", "USDP", "DAI", "USDE",
    "USDS", "PYUSD", "USDD", "UST", "USTC", "EURC",
})
_SYMBOL_RE = re.compile(r"^[A-Z0-9]{5,30}$")
_MAX_PAIRS_PER_SCAN = 100


def _finite_number(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def _positive_integer(value: Any, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{name} must be a positive integer.")
    return value


def discover_usdm_perpetual_pairs(
    exchange_info: dict,
    tickers: Iterable[dict],
    *,
    server_time_ms: int,
    quote_asset: str = "USDT",
    max_pairs: int = 50,
    min_quote_volume: float = 0.0,
    max_ticker_age_ms: int = 90_000,
    max_clock_skew_ms: int = 5_000,
    excluded_base_assets: Iterable[str] = STABLECOIN_BASE_ASSETS,
) -> dict:
    """Validate USD-M perpetual eligibility and return a bounded liquidity shortlist.

    The denominator is every eligible exchangeInfo contract, including markets
    with missing, malformed or stale ticker rows. Such rows are never silently
    dropped from coverage; they rank after all markets with usable fresh volume.
    """
    if not isinstance(exchange_info, dict) or not isinstance(exchange_info.get("symbols"), list):
        raise ValueError("exchange_info must contain a symbols list.")
    if not isinstance(quote_asset, str) or not re.fullmatch(r"[A-Z0-9]{2,10}", quote_asset.strip().upper()):
        raise ValueError("quote_asset must be a valid uppercase asset code.")
    quote_asset = quote_asset.strip().upper()
    if isinstance(max_pairs, bool) or not isinstance(max_pairs, int) or not 1 <= max_pairs <= _MAX_PAIRS_PER_SCAN:
        raise ValueError(f"max_pairs must be between 1 and {_MAX_PAIRS_PER_SCAN}.")
    server_time_ms = _positive_integer(server_time_ms, "server_time_ms")
    if isinstance(max_ticker_age_ms, bool) or not isinstance(max_ticker_age_ms, int) or max_ticker_age_ms < 0:
        raise ValueError("max_ticker_age_ms must be a non-negative integer.")
    if isinstance(max_clock_skew_ms, bool) or not isinstance(max_clock_skew_ms, int) or max_clock_skew_ms < 0:
        raise ValueError("max_clock_skew_ms must be a non-negative integer.")
    min_volume = _finite_number(min_quote_volume)
    if min_volume is None or min_volume < 0:
        raise ValueError("min_quote_volume must be a finite non-negative number.")

    excluded = {str(item).strip().upper() for item in excluded_base_assets}
    ticker_rows = list(tickers or [])
    ticker_groups: dict[str, list[dict]] = {}
    for row in ticker_rows:
        if isinstance(row, dict) and isinstance(row.get("symbol"), str):
            ticker_groups.setdefault(row["symbol"].strip().upper(), []).append(row)

    rejection_counts = {
        "invalid_market": 0,
        "duplicate_market": 0,
        "not_trading": 0,
        "not_perpetual": 0,
        "wrong_quote_asset": 0,
        "stablecoin_base": 0,
    }
    eligible: dict[str, dict] = {}
    seen_symbols: set[str] = set()
    for market in exchange_info["symbols"]:
        if not isinstance(market, dict):
            rejection_counts["invalid_market"] += 1
            continue
        symbol = market.get("symbol")
        base = market.get("baseAsset")
        quote = market.get("quoteAsset")
        if (
            not isinstance(symbol, str)
            or not isinstance(base, str)
            or not isinstance(quote, str)
        ):
            rejection_counts["invalid_market"] += 1
            continue
        symbol, base, quote = symbol.strip().upper(), base.strip().upper(), quote.strip().upper()
        if not _SYMBOL_RE.fullmatch(symbol) or not re.fullmatch(r"[A-Z0-9]{2,15}", base):
            rejection_counts["invalid_market"] += 1
            continue
        if market.get("status") != "TRADING":
            rejection_counts["not_trading"] += 1
            continue
        if market.get("contractType") != "PERPETUAL":
            rejection_counts["not_perpetual"] += 1
            continue
        if quote != quote_asset or market.get("marginAsset", quote) != quote_asset or symbol != base + quote:
            rejection_counts["wrong_quote_asset"] += 1
            continue
        if base in excluded:
            rejection_counts["stablecoin_base"] += 1
            continue
        if symbol in seen_symbols:
            rejection_counts["duplicate_market"] += 1
            eligible.pop(symbol, None)
            continue
        seen_symbols.add(symbol)
        eligible[symbol] = {
            "symbol": symbol,
            "base_asset": base,
            "quote_asset": quote,
            "contract_type": "PERPETUAL",
            "status": "TRADING",
        }

    candidates = []
    fresh_ticker_count = 0
    missing_ticker_count = 0
    stale_ticker_count = 0
    invalid_ticker_count = 0
    below_volume_count = 0
    for symbol, market in eligible.items():
        rows = ticker_groups.get(symbol, [])
        ticker = rows[0] if len(rows) == 1 else None
        ticker_status = "missing"
        quote_volume = None
        ticker_close_time = None
        ticker_age_ms = None
        if len(rows) > 1:
            ticker_status = "duplicate"
            invalid_ticker_count += 1
        elif ticker is not None:
            raw_close_time = ticker.get("closeTime")
            raw_volume = _finite_number(ticker.get("quoteVolume"))
            try:
                ticker_close_time = int(raw_close_time)
                if isinstance(raw_close_time, bool) or ticker_close_time <= 0:
                    raise ValueError
            except (TypeError, ValueError, OverflowError):
                ticker_close_time = None
            if ticker_close_time is None or raw_volume is None:
                ticker_status = "invalid"
                invalid_ticker_count += 1
            else:
                ticker_age_ms = server_time_ms - ticker_close_time
                if ticker_age_ms < -max_clock_skew_ms or ticker_age_ms > max_ticker_age_ms:
                    ticker_status = "stale"
                    stale_ticker_count += 1
                elif raw_volume < min_volume:
                    ticker_status = "below_volume_threshold"
                    below_volume_count += 1
                else:
                    ticker_status = "fresh"
                    quote_volume = raw_volume
                    fresh_ticker_count += 1
        else:
            missing_ticker_count += 1

        candidates.append({
            **market,
            "ticker_status": ticker_status,
            "quote_volume_24h": quote_volume,
            "ticker_close_time_ms": ticker_close_time,
            "ticker_age_ms": ticker_age_ms,
            "liquidity_rank": None,
        })

    candidates.sort(key=lambda row: (
        row["quote_volume_24h"] is None,
        -(row["quote_volume_24h"] or 0.0),
        row["symbol"],
    ))
    selected = candidates[:max_pairs]
    for index, row in enumerate(selected, start=1):
        row["liquidity_rank"] = index

    eligible_count = len(candidates)
    selected_count = len(selected)
    return {
        "schema_version": "1.0",
        "status": "complete" if eligible_count <= max_pairs else "partial",
        "source": "Binance USD-M Futures exchangeInfo + 24h ticker",
        "quote_asset": quote_asset,
        "server_time_ms": server_time_ms,
        "limits": {
            "max_pairs": max_pairs,
            "max_ticker_age_ms": max_ticker_age_ms,
            "max_clock_skew_ms": max_clock_skew_ms,
            "min_quote_volume": min_volume,
        },
        "counts": {
            "exchange_market_rows": len(exchange_info["symbols"]),
            "eligible_perpetual_pairs": eligible_count,
            "selected_pairs": selected_count,
            "unselected_pairs": max(0, eligible_count - selected_count),
            "fresh_tickers": fresh_ticker_count,
            "missing_tickers": missing_ticker_count,
            "stale_tickers": stale_ticker_count,
            "invalid_or_duplicate_tickers": invalid_ticker_count,
            "below_volume_threshold": below_volume_count,
            "rejected_markets": sum(rejection_counts.values()),
        },
        "rejection_counts": rejection_counts,
        "coverage": {
            "selected_fraction": selected_count / eligible_count if eligible_count else 0.0,
            "ticker_fresh_fraction": fresh_ticker_count / eligible_count if eligible_count else 0.0,
            "is_partial": eligible_count > max_pairs,
        },
        "pairs": selected,
    }
