from app import main



def test_binance_native_pair_discovery_does_not_require_coinlore(monkeypatch):
    from datetime import datetime, timezone

    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setattr(main, "BINANCE_DATA_ACCESS_ENABLED", True)
    monkeypatch.setattr(main, "UNIVERSE_SCAN_BINANCE_ENABLED", True)

    class FakeBinance:
        def get_spot_universe_snapshot(self):
            now = datetime.now(timezone.utc).isoformat()
            return {
                "received_at": now,
                "markets": [
                    {"symbol": "BTCUSDT", "baseAsset": "BTC", "quoteAsset": "USDT", "status": "TRADING", "isSpotTradingAllowed": True},
                    {"symbol": "ETHUSDT", "baseAsset": "ETH", "quoteAsset": "USDT", "status": "TRADING", "isSpotTradingAllowed": True},
                ],
                "tickers": [
                    {"symbol": "BTCUSDT", "lastPrice": "90000", "quoteVolume": "10000000"},
                    {"symbol": "ETHUSDT", "lastPrice": "3000", "quoteVolume": "5000000"},
                ],
            }

    monkeypatch.setattr(main, "binance_adapter", FakeBinance())

    class ForbiddenCoinLore:
        def get_asset_catalogue(self):
            raise AssertionError("The Binance scanner must not call CoinLore.")

    monkeypatch.setattr(main, "coinlore_adapter", ForbiddenCoinLore())
    result = main.scan_binance_pair_universe(quote_asset="USDT", universe_limit=10000)

    assert result["binance_pair_universe"]["eligible_pairs_discovered"] == 2
    assert result["counts"]["returned_candidates"] == 2
    assert {row["symbol"] for row in result["candidates"]} == {"BTCUSDT", "ETHUSDT"}
