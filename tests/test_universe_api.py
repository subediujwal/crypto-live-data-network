from app import main


def test_universe_analyze_endpoint_wires_bounded_pipeline_and_preserves_hold(monkeypatch):
    candidate = {
        "symbol": "BTCUSDT",
        "asset_id": "90",
        "name": "Bitcoin",
        "base_asset": "BTC",
        "quote_asset": "USDT",
        "venue": "binance",
        "quote_volume_24h": 50_000_000,
        "liquidity_rank": 1,
    }
    scan = {
        "status": "screened",
        "asset_universe": {"selected_asset_count": 10_000},
        "venue_snapshot": {"data_status": "aggregated_screen_only"},
        "counts": {"returned_candidates": 1},
        "candidates": [candidate],
        "quote_asset": "USDT",
        "thresholds": {"min_quote_volume": 1_000_000},
    }
    monkeypatch.setattr(main, "scan_market_universe", lambda **kwargs: scan)

    class FakeBinance:
        def get_server_time_ms(self):
            return 1_798_000_000_000

        def get_klines(self, symbol, interval, limit, *, server_time_ms):
            return {
                "exchange": "binance",
                "symbol": symbol,
                "timeframe": interval,
                "limit": limit,
                "server_time_ms": server_time_ms,
                "candles": ([{"is_closed": True, "open_time": str(i)} for i in range(200)]
                            + [{"is_closed": False, "open_time": "in-progress"}]),
            }

    monkeypatch.setattr(main, "binance_adapter", FakeBinance())
    observed = {}

    def fake_pipeline(candidates, fetch_timeframes, **kwargs):
        observed["candidate_count"] = len(candidates)
        observed["rows"] = fetch_timeframes("BTCUSDT")
        observed["kwargs"] = kwargs
        return {
            "status": "completed",
            "finished_at": "2026-12-26T00:00:00+00:00",
            "accounting": {"signal_count": 0},
            "results": [],
        }

    monkeypatch.setattr(main, "analyze_liquidity_shortlist", fake_pipeline)
    result = main.analyze_market_universe(
        quote_asset="USDT",
        min_quote_volume=1_000_000,
        min_market_cap_usd=None,
        max_deep_candidates=5,
        universe_limit=10_000,
    )

    assert observed["candidate_count"] == 1
    assert [row["timeframe"] for row in observed["rows"]] == ["1h", "4h", "1d"]
    assert all(row["limit"] == 201 for row in observed["rows"])
    assert all(len(row["candles"]) == 200 for row in observed["rows"])
    assert all(all(candle["is_closed"] is True for candle in row["candles"]) for row in observed["rows"])
    assert observed["kwargs"]["max_candidates"] == 5
    assert result["decision"]["signal"] == "HOLD"
    assert result["decision"]["signal_count"] == 0
    assert result["decision"]["signal_eligible"] is False
