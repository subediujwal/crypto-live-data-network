from datetime import datetime, timedelta, timezone

import pytest

from app.analysis.universe_scanner import screen_spot_universe


NOW = datetime(2026, 12, 26, 0, 0, tzinfo=timezone.utc)
SNAPSHOT = NOW.isoformat()


def asset(asset_id, name, symbol, market_cap=50_000_000, age_seconds=30):
    return {
        "id": str(asset_id),
        "name": name,
        "symbol": symbol,
        "market_cap_usd": market_cap,
        "source_timestamp": (NOW - timedelta(seconds=age_seconds)).isoformat(),
        "identity_received_at": (NOW - timedelta(seconds=age_seconds)).isoformat(),
    }


def market(symbol, base, quote="USDT", status="TRADING", spot=True):
    return {
        "symbol": symbol,
        "baseAsset": base,
        "quoteAsset": quote,
        "status": status,
        "isSpotTradingAllowed": spot,
    }


def ticker(symbol, volume=2_000_000, price=1.0, change=2.0):
    return {
        "symbol": symbol,
        "quoteVolume": str(volume),
        "lastPrice": str(price),
        "priceChangePercent": str(change),
    }


def run(assets=None, markets=None, tickers=None, **kwargs):
    snapshot_received_at = kwargs.pop("snapshot_received_at", SNAPSHOT)
    return screen_spot_universe(
        assets if assets is not None else [asset("1", "Bitcoin", "BTC")],
        markets if markets is not None else [market("BTCUSDT", "BTC")],
        tickers if tickers is not None else [ticker("BTCUSDT")],
        venue="binance",
        snapshot_received_at=snapshot_received_at,
        now=NOW,
        **kwargs,
    )


def test_returns_fresh_unique_spot_pairs_ranked_by_quote_volume():
    result = run(
        assets=[asset("1", "Bitcoin", "BTC"), asset("2", "Ether", "ETH")],
        markets=[market("BTCUSDT", "BTC"), market("ETHUSDT", "ETH")],
        tickers=[ticker("BTCUSDT", 3_000_000), ticker("ETHUSDT", 8_000_000)],
    )

    assert result["status"] == "screened"
    assert result["counts"]["assets_requested"] == 2
    assert result["counts"]["eligible_pairs"] == 2
    assert [row["symbol"] for row in result["candidates"]] == ["ETHUSDT", "BTCUSDT"]
    assert result["candidates"][0]["liquidity_rank"] == 1
    assert result["candidates"][0]["live_verified"] is False
    assert result["candidates"][0]["technical_analysis_status"] == "not_run"


def test_ambiguous_asset_symbols_are_excluded_instead_of_guessed():
    result = run(
        assets=[
            asset("1", "Wrapped Example", "ABC"),
            asset("2", "Example Token", "ABC"),
        ],
        markets=[market("ABCUSDT", "ABC")],
        tickers=[ticker("ABCUSDT")],
    )

    assert result["status"] == "no_eligible_pairs"
    assert result["counts"]["ambiguous_asset_symbols"] == 1
    assert result["candidates"] == []


def test_duplicate_asset_ids_and_duplicate_tickers_are_counted_and_excluded():
    result = run(
        assets=[asset("1", "Bitcoin", "BTC"), asset("1", "Bitcoin duplicate", "BTC")],
        markets=[market("BTCUSDT", "BTC")],
        tickers=[ticker("BTCUSDT"), ticker("BTCUSDT")],
    )

    assert result["counts"]["duplicate_asset_ids"] == 1
    assert result["counts"]["duplicate_ticker_symbols"] == 1
    assert result["candidates"] == []


def test_stablecoin_base_asset_is_excluded():
    result = run(
        assets=[asset("1", "USD Coin", "USDC")],
        markets=[market("USDCUSDT", "USDC")],
        tickers=[ticker("USDCUSDT", 50_000_000)],
    )

    assert result["counts"]["stablecoins_excluded"] == 1
    assert result["candidates"] == []


def test_inactive_and_non_spot_markets_are_excluded():
    result = run(
        assets=[asset("1", "Bitcoin", "BTC"), asset("2", "Ether", "ETH")],
        markets=[
            market("BTCUSDT", "BTC", status="BREAK"),
            market("ETHUSDT", "ETH", spot=False),
        ],
        tickers=[ticker("BTCUSDT"), ticker("ETHUSDT")],
    )

    assert result["counts"]["tradable_spot_markets"] == 0
    assert result["candidates"] == []


def test_missing_or_stale_asset_source_timestamp_is_not_accepted():
    stale = asset("1", "Bitcoin", "BTC", age_seconds=901)
    missing = asset("2", "Ether", "ETH")
    missing["source_timestamp"] = None
    result = run(
        assets=[stale, missing],
        markets=[market("BTCUSDT", "BTC"), market("ETHUSDT", "ETH")],
        tickers=[ticker("BTCUSDT"), ticker("ETHUSDT")],
    )

    assert result["counts"]["stale_or_untimestamped_assets"] == 2
    assert result["candidates"] == []


def test_stale_or_missing_ticker_snapshot_fails_closed():
    stale_time = (NOW - timedelta(seconds=91)).isoformat()
    result = run(snapshot_received_at=stale_time)

    assert result["status"] == "unavailable"
    assert result["candidates"] == []
    assert "stale" in result["failure_reason"]


def test_invalid_and_low_liquidity_or_market_cap_rows_are_rejected():
    result = run(
        assets=[
            asset("1", "Bitcoin", "BTC", market_cap=4_999_999),
            asset("2", "Ether", "ETH", market_cap=50_000_000),
            asset("3", "Solana", "SOL", market_cap=50_000_000),
        ],
        markets=[
            market("BTCUSDT", "BTC"),
            market("ETHUSDT", "ETH"),
            market("SOLUSDT", "SOL"),
        ],
        tickers=[
            ticker("BTCUSDT", 20_000_000),
            ticker("ETHUSDT", 999_999),
            ticker("SOLUSDT", "NaN"),
        ],
        min_market_cap_usd=5_000_000,
    )

    assert result["counts"]["below_market_cap_threshold"] == 1
    assert result["counts"]["below_quote_volume_threshold"] == 1
    assert result["counts"]["missing_or_invalid_quote_volume"] == 1
    assert result["candidates"] == []


def test_duplicate_exchange_market_symbol_is_not_used():
    result = run(
        markets=[market("BTCUSDT", "BTC"), market("BTCUSDT", "BTC")],
    )

    assert result["candidates"] == []


def test_candidate_limit_is_applied_after_full_eligibility_accounting():
    result = run(
        assets=[
            asset("1", "Bitcoin", "BTC"),
            asset("2", "Ether", "ETH"),
            asset("3", "Solana", "SOL"),
        ],
        markets=[
            market("BTCUSDT", "BTC"),
            market("ETHUSDT", "ETH"),
            market("SOLUSDT", "SOL"),
        ],
        tickers=[
            ticker("BTCUSDT", 3_000_000),
            ticker("ETHUSDT", 8_000_000),
            ticker("SOLUSDT", 5_000_000),
        ],
        max_candidates=2,
    )

    assert result["counts"]["eligible_pairs"] == 3
    assert result["counts"]["returned_candidates"] == 2
    assert result["eligible_pair_count_before_limit"] == 3


def test_rejects_naive_now_and_invalid_limits():
    with pytest.raises(ValueError, match="timezone-aware"):
        run(now=datetime(2026, 12, 26))
    with pytest.raises(ValueError, match="max_candidates"):
        run(max_candidates=0)
    with pytest.raises(ValueError, match="positive finite"):
        run(min_quote_volume=float("inf"))


def test_missing_market_cap_is_allowed_when_no_market_cap_threshold_is_requested():
    row = asset("1", "New Asset", "NEW")
    row["market_cap_usd"] = None
    result = run(
        assets=[row],
        markets=[market("NEWUSDT", "NEW")],
        tickers=[ticker("NEWUSDT", 5_000_000)],
    )

    assert result["status"] == "screened"
    assert result["counts"]["missing_or_invalid_market_cap"] == 1
    assert result["candidates"][0]["market_cap_usd"] is None
    assert result["candidates"][0]["market_cap_source"] is None



def test_universe_selector_caps_at_10000_and_orders_by_provider_rank():
    from app.analysis.universe_scanner import select_asset_universe

    rows = [
        {"id": str(index), "provider_rank": index}
        for index in range(10_001, 0, -1)
    ]
    selected = select_asset_universe(rows)

    assert len(selected) == 10_000
    assert selected[0]["id"] == "1"
    assert selected[-1]["id"] == "10000"
    assert len(rows) == 10_001  # selection does not mutate or truncate source rows


def test_universe_selector_uses_stable_provider_id_for_rank_ties_and_unranked():
    from app.analysis.universe_scanner import select_asset_universe

    rows = [
        {"id": "z", "provider_rank": 5},
        {"id": "b", "provider_rank": None},
        {"id": "a", "provider_rank": 5},
        {"id": "c", "provider_rank": None},
        {"id": "earlier", "provider_rank": 2},
    ]
    result = select_asset_universe(rows, limit=5)

    assert [row["id"] for row in result] == ["earlier", "a", "z", "b", "c"]


def test_universe_selector_rejects_invalid_limits():
    from app.analysis.universe_scanner import select_asset_universe

    for value in (0, -1, 10_001, True, 1.5):
        with pytest.raises(ValueError, match="limit"):
            select_asset_universe([], limit=value)


def test_market_without_explicit_spot_permission_is_not_eligible():
    unconfirmed = market("BTCUSDT", "BTC")
    unconfirmed.pop("isSpotTradingAllowed")
    result = run(
        markets=[unconfirmed],
        tickers=[ticker("BTCUSDT")],
    )

    assert result["counts"]["tradable_spot_markets"] == 0
    assert result["candidates"] == []


def test_market_cap_provenance_is_never_invented():
    row = asset("1", "Bitcoin", "BTC")
    row["market_cap_source"] = None
    row["market_cap_source_timestamp"] = None
    result = run(assets=[row], min_market_cap_usd=None)

    assert result["candidates"][0]["market_cap_source"] is None
    assert result["candidates"][0]["market_cap_source_timestamp"] is None


def test_invalid_asset_identity_rows_are_counted():
    result = run(assets=[
        asset("1", "Bitcoin", "BTC"),
        {"id": "", "name": "Invalid", "symbol": "BAD"},
        None,
    ])

    assert result["counts"]["assets_requested"] == 3
    assert result["counts"]["invalid_asset_identity_rows"] == 2
    assert result["counts"]["eligible_pairs"] == 1


def test_universe_selector_falls_back_to_valid_market_cap_rank_when_provider_rank_is_malformed():
    from app.analysis.universe_scanner import select_asset_universe

    rows = [
        {"id": "later", "provider_rank": "invalid", "market_cap_rank": 8},
        {"id": "first", "provider_rank": 3, "market_cap_rank": 9},
        {"id": "unranked", "provider_rank": "bad", "market_cap_rank": None},
    ]

    assert [row["id"] for row in select_asset_universe(rows)] == [
        "first", "later", "unranked"
    ]
