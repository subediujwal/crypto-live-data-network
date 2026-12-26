from app.analysis.binance_futures_universe import discover_usdm_perpetual_pairs


SERVER_TIME = 1_800_000_000_000


def market(symbol, base, **overrides):
    row = {
        "symbol": symbol,
        "baseAsset": base,
        "quoteAsset": "USDT",
        "marginAsset": "USDT",
        "contractType": "PERPETUAL",
        "status": "TRADING",
    }
    row.update(overrides)
    return row


def ticker(symbol, volume, *, close_time=SERVER_TIME):
    return {"symbol": symbol, "quoteVolume": str(volume), "closeTime": close_time}


def discover(markets, tickers, **kwargs):
    return discover_usdm_perpetual_pairs(
        {"symbols": markets},
        tickers,
        server_time_ms=SERVER_TIME,
        **kwargs,
    )


def test_only_trading_usdt_perpetual_contracts_are_eligible():
    result = discover(
        [
            market("BTCUSDT", "BTC"),
            market("ETHUSDT", "ETH", contractType="CURRENT_QUARTER"),
            market("BNBUSDT", "BNB", status="BREAK"),
            market("USDCUSDT", "USDC"),
            market("ETHBTC", "ETH", quoteAsset="BTC", marginAsset="BTC"),
        ],
        [ticker("BTCUSDT", 100_000_000)],
    )
    assert [row["symbol"] for row in result["pairs"]] == ["BTCUSDT"]
    assert result["counts"]["eligible_perpetual_pairs"] == 1
    assert result["rejection_counts"]["not_perpetual"] == 1
    assert result["rejection_counts"]["not_trading"] == 1
    assert result["rejection_counts"]["stablecoin_base"] == 1
    assert result["rejection_counts"]["wrong_quote_asset"] == 1


def test_ranks_fresh_tickers_by_quote_volume_and_enforces_hard_cap():
    markets = [market(f"COIN{i}USDT", f"COIN{i}") for i in range(1, 5)]
    tickers = [
        ticker("COIN1USDT", 10),
        ticker("COIN2USDT", 40),
        ticker("COIN3USDT", 20),
        ticker("COIN4USDT", 30),
    ]
    result = discover(markets, tickers, max_pairs=2)
    assert [row["symbol"] for row in result["pairs"]] == ["COIN2USDT", "COIN4USDT"]
    assert [row["liquidity_rank"] for row in result["pairs"]] == [1, 2]
    assert result["status"] == "partial"
    assert result["counts"]["eligible_perpetual_pairs"] == 4
    assert result["counts"]["selected_pairs"] == 2
    assert result["counts"]["unselected_pairs"] == 2
    assert result["coverage"]["is_partial"] is True


def test_missing_ticker_remains_in_eligible_denominator():
    result = discover(
        [market("BTCUSDT", "BTC"), market("ETHUSDT", "ETH")],
        [ticker("BTCUSDT", 100)],
        max_pairs=2,
    )
    assert result["counts"]["eligible_perpetual_pairs"] == 2
    assert result["counts"]["missing_tickers"] == 1
    assert result["pairs"][0]["symbol"] == "BTCUSDT"
    assert result["pairs"][1]["symbol"] == "ETHUSDT"
    assert result["pairs"][1]["ticker_status"] == "missing"
    assert result["pairs"][1]["quote_volume_24h"] is None


def test_stale_and_future_tickers_are_not_used_for_liquidity_ranking():
    result = discover(
        [
            market("BTCUSDT", "BTC"),
            market("ETHUSDT", "ETH"),
            market("BNBUSDT", "BNB"),
        ],
        [
            ticker("BTCUSDT", 1_000, close_time=SERVER_TIME - 90_001),
            ticker("ETHUSDT", 2_000, close_time=SERVER_TIME + 5_001),
            ticker("BNBUSDT", 3_000, close_time=SERVER_TIME - 1_000),
        ],
    )
    assert result["pairs"][0]["symbol"] == "BNBUSDT"
    assert result["counts"]["fresh_tickers"] == 1
    assert result["counts"]["stale_tickers"] == 2
    assert all(row["quote_volume_24h"] is None for row in result["pairs"][1:])


def test_duplicate_market_and_duplicate_ticker_fail_closed():
    result = discover(
        [market("BTCUSDT", "BTC"), market("BTCUSDT", "BTC"), market("ETHUSDT", "ETH")],
        [
            ticker("BTCUSDT", 100),
            ticker("BTCUSDT", 200),
            ticker("ETHUSDT", 50),
        ],
    )
    assert result["counts"]["eligible_perpetual_pairs"] == 1
    assert result["rejection_counts"]["duplicate_market"] == 1
    assert result["counts"]["invalid_or_duplicate_tickers"] == 0
    assert result["pairs"][0]["symbol"] == "ETHUSDT"


def test_duplicate_ticker_rows_are_not_arbitrarily_selected():
    result = discover(
        [market("BTCUSDT", "BTC")],
        [ticker("BTCUSDT", 100), ticker("BTCUSDT", 200)],
    )
    assert result["pairs"][0]["ticker_status"] == "duplicate"
    assert result["pairs"][0]["quote_volume_24h"] is None
    assert result["counts"]["invalid_or_duplicate_tickers"] == 1


def test_invalid_scan_bounds_and_server_clock_are_rejected():
    for kwargs in ({"max_pairs": 101}, {"max_pairs": 0}, {"server_time_ms": True}):
        options = {"max_pairs": 50}
        options.update(kwargs)
        try:
            discover_usdm_perpetual_pairs(
                {"symbols": []}, [], server_time_ms=SERVER_TIME, **options
            )
        except ValueError:
            pass
        else:
            raise AssertionError(f"Expected ValueError for {kwargs}")
