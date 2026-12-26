"""Deterministic first-pass screening of an asset universe against one spot venue.

This module is deliberately pure: it performs no network requests, never infers
exchange listings from symbols alone, and never emits a BUY/SELL recommendation.
It converts an aggregated asset catalogue plus a fresh venue snapshot into a
liquidity-ranked shortlist for subsequent, separately verified candle research.
"""
from __future__ import annotations

from datetime import datetime, timezone
import math
from typing import Any, Iterable


STABLECOIN_SYMBOLS = frozenset({
    "USDT", "USDC", "BUSD", "FDUSD", "TUSD", "USDP", "DAI", "USDE",
    "USDS", "PYUSD", "USDD", "UST", "USTC", "EURC", "USDX",
})


def _utc(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.utcoffset() is None:
        return None
    return parsed.astimezone(timezone.utc)


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return parsed if math.isfinite(parsed) else None


def _positive(value: Any) -> float | None:
    parsed = _number(value)
    return parsed if parsed is not None and parsed > 0 else None


MAX_UNIVERSE_ASSETS = 10_000


def asset_provider_rank(asset: dict) -> int | None:
    """Return a valid provider rank, falling back to the market-cap rank."""
    if not isinstance(asset, dict):
        return None
    rank = asset.get("provider_rank")
    if isinstance(rank, bool) or not isinstance(rank, int) or rank < 1:
        rank = asset.get("market_cap_rank")
    return rank if isinstance(rank, int) and not isinstance(rank, bool) and rank > 0 else None


def select_asset_universe(assets: Iterable[dict], *, limit: int = MAX_UNIVERSE_ASSETS) -> list[dict]:
    """Select a deterministic provider-rank-ordered slice of at most 10,000 assets."""
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= MAX_UNIVERSE_ASSETS:
        raise ValueError(f"limit must be between 1 and {MAX_UNIVERSE_ASSETS}")
    rows = [row for row in (assets or []) if isinstance(row, dict)]

    def rank_key(row: dict) -> tuple:
        rank = asset_provider_rank(row)
        if rank is None:
            return (1, 0, str(row.get("id", "")))
        return (0, rank, str(row.get("id", "")))

    rows.sort(key=rank_key)
    return rows[:limit]


def screen_spot_universe(
    assets: Iterable[dict],
    markets: Iterable[dict],
    tickers: Iterable[dict],
    *,
    venue: str,
    quote_asset: str = "USDT",
    min_quote_volume: float = 1_000_000.0,
    min_market_cap_usd: float | None = None,
    max_candidates: int = 100,
    snapshot_received_at: str | None,
    now: datetime | None = None,
    max_snapshot_age_seconds: int = 90,
    max_asset_age_seconds: int = 86_400,
    excluded_symbols: Iterable[str] = STABLECOIN_SYMBOLS,
) -> dict:
    """Return an auditable, venue-specific liquidity shortlist.

    Asset identity is matched by a unique base-asset symbol only after duplicate
    symbols have been removed from the catalogue. Exchange market metadata must
    independently confirm a TRADING spot pair against the requested quote asset.
    The venue snapshot and asset-identity receipt timestamp must both be fresh.
    Market cap is optional unless a minimum-cap threshold is requested. The
    output is a screening result, not a technical signal.
    """
    if not isinstance(venue, str) or not venue.strip():
        raise ValueError("venue is required")
    if not isinstance(quote_asset, str) or not quote_asset.strip():
        raise ValueError("quote_asset is required")
    if isinstance(max_candidates, bool) or not isinstance(max_candidates, int) or not 1 <= max_candidates <= 500:
        raise ValueError("max_candidates must be between 1 and 500")
    if isinstance(max_snapshot_age_seconds, bool) or not isinstance(max_snapshot_age_seconds, int) or max_snapshot_age_seconds < 1:
        raise ValueError("max_snapshot_age_seconds must be a positive integer")
    if isinstance(max_asset_age_seconds, bool) or not isinstance(max_asset_age_seconds, int) or max_asset_age_seconds < 1:
        raise ValueError("max_asset_age_seconds must be a positive integer")
    minimum_volume = _positive(min_quote_volume)
    minimum_cap = None if min_market_cap_usd is None else _positive(min_market_cap_usd)
    if minimum_volume is None or (min_market_cap_usd is not None and minimum_cap is None):
        raise ValueError("minimum volume and any market cap threshold must be positive finite numbers")

    if now is not None and (not isinstance(now, datetime) or now.utcoffset() is None):
        raise ValueError("now must be a timezone-aware datetime")
    now_utc = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    snapshot_time = _utc(snapshot_received_at)
    excluded = {str(item).strip().upper() for item in excluded_symbols if str(item).strip()}
    quote = quote_asset.strip().upper()
    venue_name = venue.strip().lower()

    counts = {
        "assets_requested": 0,
        "assets_with_valid_identity": 0,
        "invalid_asset_rows": 0,
        "duplicate_asset_ids": 0,
        "ambiguous_asset_symbols": 0,
        "ambiguous_asset_rows": 0,
        "asset_symbols_with_spot_pair": 0,
        "asset_symbols_without_spot_pair": 0,
        "valid_trading_assets": 0,
        "eligible_assets": 0,
        "invalid_market_rows": 0,
        "duplicate_market_symbols": 0,
        "invalid_ticker_rows": 0,
        "stablecoins_excluded": 0,
        "stale_or_untimestamped_assets": 0,
        "tradable_spot_markets": 0,
        "markets_without_ticker": 0,
        "duplicate_ticker_symbols": 0,
        "missing_or_invalid_market_cap": 0,
        "below_market_cap_threshold": 0,
        "missing_or_invalid_quote_volume": 0,
        "missing_or_invalid_last_price": 0,
        "below_quote_volume_threshold": 0,
        "eligible_pairs": 0,
        "returned_candidates": 0,
    }

    asset_rows = list(assets or [])
    counts["assets_requested"] = len(asset_rows)
    by_symbol: dict[str, list[dict]] = {}
    seen_ids: set[str] = set()
    for row in asset_rows:
        if not isinstance(row, dict):
            continue
        asset_id = row.get("id")
        name = row.get("name")
        symbol = row.get("symbol")
        valid_id = (
            isinstance(asset_id, (str, int))
            and not isinstance(asset_id, bool)
            and str(asset_id).strip()
        )
        valid_name = isinstance(name, str) and bool(name.strip())
        valid_symbol = isinstance(symbol, str) and bool(symbol.strip())
        if not (valid_id and valid_name and valid_symbol):
            counts["invalid_asset_rows"] += 1
            continue
        asset_id = str(asset_id).strip()
        symbol = str(symbol).strip().upper()
        if asset_id in seen_ids:
            counts["duplicate_asset_ids"] += 1
            continue
        seen_ids.add(asset_id)
        counts["assets_with_valid_identity"] += 1
        by_symbol.setdefault(symbol, []).append(row)

    ambiguous = {symbol for symbol, rows in by_symbol.items() if len(rows) != 1}
    counts["ambiguous_asset_symbols"] = len(ambiguous)
    counts["ambiguous_asset_rows"] = sum(len(by_symbol[symbol]) for symbol in ambiguous)
    for symbol in excluded:
        if symbol in by_symbol:
            counts["stablecoins_excluded"] += len(by_symbol[symbol])

    market_by_symbol: dict[str, dict] = {}
    duplicate_markets: set[str] = set()
    for market in markets or []:
        if not isinstance(market, dict):
            continue
        symbol = market.get("symbol")
        base = market.get("baseAsset")
        quote_market = market.get("quoteAsset")
        if not all(isinstance(value, str) and value.strip() for value in (symbol, base, quote_market)):
            counts["invalid_market_rows"] += 1
            continue
        if quote_market.strip().upper() != quote:
            continue
        if str(market.get("status", "")).upper() != "TRADING":
            continue
        if market.get("isSpotTradingAllowed") is not True:
            continue
        market_symbol = symbol.strip().upper()
        if market_symbol in market_by_symbol or market_symbol in duplicate_markets:
            market_by_symbol.pop(market_symbol, None)
            duplicate_markets.add(market_symbol)
            continue
        market_by_symbol[market_symbol] = market
    counts["duplicate_market_symbols"] = len(duplicate_markets)
    counts["tradable_spot_markets"] = len(market_by_symbol)
    matched_bases = {
        str(market.get("baseAsset", "")).strip().upper()
        for market in market_by_symbol.values()
    }
    eligible_asset_symbols = set(by_symbol) - ambiguous - excluded
    counts["asset_symbols_with_spot_pair"] = len(eligible_asset_symbols & matched_bases)
    counts["asset_symbols_without_spot_pair"] = len(eligible_asset_symbols - matched_bases)

    ticker_rows: dict[str, dict] = {}
    duplicate_tickers: set[str] = set()
    for ticker in tickers or []:
        if not isinstance(ticker, dict) or not isinstance(ticker.get("symbol"), str):
            counts["invalid_ticker_rows"] += 1
            continue
        symbol = ticker["symbol"].strip().upper()
        if not symbol:
            continue
        if symbol in ticker_rows:
            duplicate_tickers.add(symbol)
        else:
            ticker_rows[symbol] = ticker
    for symbol in duplicate_tickers:
        ticker_rows.pop(symbol, None)
    counts["duplicate_ticker_symbols"] = len(duplicate_tickers)

    snapshot_age = None if snapshot_time is None else (now_utc - snapshot_time).total_seconds()
    snapshot_valid = (
        snapshot_age is not None
        and -5 <= snapshot_age <= max_snapshot_age_seconds
    )
    candidates = []
    valid_trading_bases: set[str] = set()
    if snapshot_valid:
        for market_symbol, market in market_by_symbol.items():
            base = str(market.get("baseAsset", "")).strip().upper()
            if base in excluded or base in ambiguous:
                continue
            asset_matches = by_symbol.get(base, [])
            if len(asset_matches) != 1:
                continue
            ticker = ticker_rows.get(market_symbol)
            if ticker is None or market_symbol in duplicate_tickers:
                counts["markets_without_ticker"] += 1
                continue

            asset = asset_matches[0]
            identity_time = _utc(
                asset.get("identity_received_at")
                or asset.get("received_at")
                or asset.get("source_timestamp")
            )
            asset_age = None if identity_time is None else (now_utc - identity_time).total_seconds()
            if asset_age is None or asset_age < -5 or asset_age > max_asset_age_seconds:
                counts["stale_or_untimestamped_assets"] += 1
                continue
            valid_trading_bases.add(base)

            market_cap = _positive(asset.get("market_cap_usd"))
            if market_cap is None:
                counts["missing_or_invalid_market_cap"] += 1
            if minimum_cap is not None and (market_cap is None or market_cap < minimum_cap):
                counts["below_market_cap_threshold"] += 1
                continue

            quote_volume = _positive(ticker.get("quoteVolume"))
            if quote_volume is None:
                counts["missing_or_invalid_quote_volume"] += 1
                continue
            if quote_volume < minimum_volume:
                counts["below_quote_volume_threshold"] += 1
                continue

            last_price = _positive(ticker.get("lastPrice"))
            if last_price is None:
                counts["missing_or_invalid_last_price"] += 1
                continue
            change = _number(ticker.get("priceChangePercent"))
            candidates.append({
                "asset_id": str(asset["id"]),
                "name": str(asset["name"]),
                "base_asset": base,
                "symbol": market_symbol,
                "quote_asset": quote,
                "venue": venue_name,
                "last_price": last_price,
                "quote_volume_24h": quote_volume,
                "price_change_24h_pct": change,
                "market_cap_usd": market_cap,
                "market_cap_source": asset.get("market_cap_source") or asset.get("market_data_source"),
                "market_cap_source_timestamp": (
                    asset.get("market_cap_source_timestamp")
                    or asset.get("market_data_source_timestamp")
                ),
                "asset_identity_received_at": (
                    asset.get("identity_received_at") or asset.get("received_at") or asset.get("source_timestamp")
                ),
                "ticker_snapshot_received_at": snapshot_received_at,
                "data_status": "aggregated_screen_only",
                "live_verified": False,
                "technical_analysis_status": "not_run",
            })

    counts["valid_trading_assets"] = len(valid_trading_bases)
    candidates.sort(key=lambda row: (
        -row["quote_volume_24h"],
        -(row["market_cap_usd"] or 0),
        row["symbol"],
    ))
    pair_count = len(candidates)
    unique_candidates = []
    seen_asset_ids = set()
    for candidate in candidates:
        asset_id = candidate["asset_id"]
        if asset_id in seen_asset_ids:
            continue
        seen_asset_ids.add(asset_id)
        unique_candidates.append(candidate)
    counts["eligible_assets"] = len(unique_candidates)
    candidates = unique_candidates
    for index, candidate in enumerate(candidates, start=1):
        candidate["liquidity_rank"] = index
    counts["eligible_pairs"] = pair_count
    selected = candidates[:max_candidates]
    counts["returned_candidates"] = len(selected)

    if not snapshot_valid:
        status = "unavailable"
        failure_reason = (
            "A timezone-aware, fresh ticker snapshot timestamp is required; "
            "the venue snapshot is missing, stale, or future-dated."
        )
    elif not selected:
        status = "no_eligible_pairs"
        failure_reason = None
    else:
        status = "screened"
        failure_reason = None

    return {
        "schema_version": "1.0",
        "status": status,
        "venue": venue_name,
        "quote_asset": quote,
        "source": "CoinLore global asset identity catalogue + venue-native spot market metadata and 24h ticker snapshot",
        "generated_at": now_utc.isoformat(),
        "ticker_snapshot_received_at": snapshot_received_at,
        "ticker_snapshot_age_seconds": None if snapshot_age is None else round(snapshot_age, 3),
        "thresholds": {
            "min_quote_volume": minimum_volume,
            "min_market_cap_usd": minimum_cap,
            "max_candidates": max_candidates,
            "max_snapshot_age_seconds": max_snapshot_age_seconds,
            "max_asset_age_seconds": max_asset_age_seconds,
        },
        "counts": counts,
        "eligible_pair_count_before_limit": pair_count,
        "candidates": selected,
        "limitations": [
            "This is a first-pass liquidity and identity screen, not technical analysis or a BUY/SELL signal.",
            "CoinLore market capitalization is optional aggregated reference data; venue ticker volume is specific to the selected spot venue.",
            "Assets outside the optional Top 10,000 enrichment can still qualify by venue liquidity; their market capitalization remains null.",
            "Ticker snapshots are collection-time observations and do not prove event-time freshness or executable liquidity.",
            "Only uniquely identified base-asset symbols with a confirmed TRADING spot pair are matched; ambiguous symbols are excluded.",
            "Every returned candidate requires separate completed-candle, same-venue, freshness and technical-structure verification.",
            "No order execution or automated trading is performed.",
        ],
        "failure_reason": failure_reason,
        "live_verified": False,
    }


LEVERAGED_TOKEN_SUFFIXES = ("UP", "DOWN", "BULL", "BEAR")


def discover_binance_spot_usdt_pairs(
    markets: Iterable[dict],
    tickers: Iterable[dict],
    *,
    quote_asset: str = "USDT",
    excluded_base_assets: Iterable[str] = STABLECOIN_SYMBOLS,
    max_pairs: int = 10_000,
) -> dict:
    """Discover every eligible active Binance Spot pair for a quote asset.

    This direct venue universe does not depend on a third-party coin catalogue.
    Missing ticker rows remain visible with an explicit unavailable liquidity
    status; they are not silently removed from the discovered pair denominator.
    """
    if not isinstance(quote_asset, str) or not quote_asset.strip():
        raise ValueError("quote_asset is required")
    if isinstance(max_pairs, bool) or not isinstance(max_pairs, int) or not 1 <= max_pairs <= 10_000:
        raise ValueError("max_pairs must be between 1 and 10000")
    quote = quote_asset.strip().upper()
    excluded = {str(value).strip().upper() for value in excluded_base_assets}
    market_rows = list(markets or [])
    ticker_rows = list(tickers or [])
    ticker_map: dict[str, dict] = {}
    duplicate_tickers: set[str] = set()
    invalid_tickers = 0
    for ticker in ticker_rows:
        if not isinstance(ticker, dict) or not isinstance(ticker.get("symbol"), str):
            invalid_tickers += 1
            continue
        symbol = ticker["symbol"].strip().upper()
        if not symbol:
            invalid_tickers += 1
            continue
        if symbol in ticker_map:
            duplicate_tickers.add(symbol)
        else:
            ticker_map[symbol] = ticker
    for symbol in duplicate_tickers:
        ticker_map.pop(symbol, None)

    markets_by_symbol: dict[str, dict] = {}
    duplicate_markets: set[str] = set()
    invalid_markets = 0
    valid_market_rows = 0
    active_spot_quote_markets = 0
    excluded_stablecoins = 0
    excluded_leveraged = 0
    for market in market_rows:
        if not isinstance(market, dict):
            invalid_markets += 1
            continue
        symbol = market.get("symbol")
        base = market.get("baseAsset")
        market_quote = market.get("quoteAsset")
        if not all(isinstance(value, str) and value.strip() for value in (symbol, base, market_quote)):
            invalid_markets += 1
            continue
        valid_market_rows += 1
        if market_quote.strip().upper() != quote:
            continue
        if str(market.get("status", "")).upper() != "TRADING" or market.get("isSpotTradingAllowed") is not True:
            continue
        symbol = symbol.strip().upper()
        base = base.strip().upper()
        if symbol != base + quote or not symbol.isalnum() or not base.isalnum():
            invalid_markets += 1
            continue
        active_spot_quote_markets += 1
        if base in excluded:
            excluded_stablecoins += 1
            continue
        if len(base) > 3 and base.endswith(LEVERAGED_TOKEN_SUFFIXES):
            excluded_leveraged += 1
            continue
        if symbol in markets_by_symbol or symbol in duplicate_markets:
            markets_by_symbol.pop(symbol, None)
            duplicate_markets.add(symbol)
            continue
        markets_by_symbol[symbol] = market

    pairs = []
    for symbol, market in markets_by_symbol.items():
        ticker = ticker_map.get(symbol)
        last_price = _positive(ticker.get("lastPrice")) if ticker else None
        quote_volume = _positive(ticker.get("quoteVolume")) if ticker else None
        pairs.append({
            "symbol": symbol,
            "base_asset": str(market["baseAsset"]).strip().upper(),
            "quote_asset": quote,
            "status": "TRADING",
            "spot_trading_allowed": True,
            "last_price": last_price,
            "quote_volume_24h": quote_volume,
            "ticker_status": "available" if last_price is not None and quote_volume is not None else "unavailable",
            "market_source": "Binance Spot exchangeInfo",
            "ticker_source": "Binance Spot 24h ticker" if ticker else None,
        })
    pairs.sort(key=lambda row: (
        row["quote_volume_24h"] is None,
        -(row["quote_volume_24h"] or 0.0),
        row["symbol"],
    ))
    total = len(pairs)
    selected = pairs[:max_pairs]
    return {
        "provider": "binance_spot",
        "quote_asset": quote,
        "market_rows_received": len(market_rows),
        "ticker_rows_received": len(ticker_rows),
        "valid_market_rows": valid_market_rows,
        "active_spot_quote_markets": active_spot_quote_markets,
        "status": "discovered",
        "discovery_status": "complete" if total <= max_pairs else "partial",
        "eligible_pairs_discovered": total,
        "pairs_returned": len(selected),
        "truncated_pairs": max(0, total - len(selected)),
        "pairs_with_ticker": sum(row["ticker_status"] == "available" for row in selected),
        "pairs_without_ticker": sum(row["ticker_status"] != "available" for row in selected),
        "invalid_market_rows": invalid_markets,
        "duplicate_market_symbols": len(duplicate_markets),
        "invalid_ticker_rows": invalid_tickers,
        "duplicate_ticker_symbols": len(duplicate_tickers),
        "stablecoin_pairs_excluded": excluded_stablecoins,
        "leveraged_token_pairs_excluded": excluded_leveraged,
        "pairs": selected,
    }
