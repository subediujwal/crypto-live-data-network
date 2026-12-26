from datetime import datetime, timezone

from app import main


def test_market_scanner_processes_pair_universe_in_bounded_500_pair_batches(monkeypatch):
    from datetime import datetime, timezone

    pairs = [
        {
            "symbol": f"COIN{index}USDT",
            "base_asset": f"COIN{index}",
            "quote_asset": "USDT",
            "quote_volume_24h": 10_000_000 - index,
            "ticker_status": "available",
        }
        for index in range(501)
    ]
    scan = {
        "status": "screened",
        "scan_started_at": datetime.now(timezone.utc).isoformat(),
        "quote_asset": "USDT",
        "venue_snapshot": {"received_at": datetime.now(timezone.utc).isoformat()},
        "binance_pair_universe": {
            "market_rows_received": 600,
            "valid_market_rows": 600,
            "active_spot_quote_markets": 501,
            "eligible_pairs_discovered": 501,
            "pairs_returned": 501,
            "discovery_status": "complete",
            "pairs": pairs,
        },
        "candidates": [],
    }
    monkeypatch.setattr(main, "scan_binance_pair_universe", lambda **kwargs: scan)

    class FakeBinance:
        def get_server_time_ms(self, *, force_refresh=False):
            return int(datetime.now(timezone.utc).timestamp() * 1000)

        def get_klines(self, symbol, interval, limit, *, server_time_ms):
            now = datetime.now(timezone.utc).isoformat()
            return {
                "exchange": "binance",
                "symbol": symbol,
                "timeframe": interval,
                "source": "fixture",
                "received_at": now,
                "completion_time_reference": "exchange_server_time",
                "completion_time_timestamp": now,
                "candles": [],
            }

    monkeypatch.setattr(main, "binance_adapter", FakeBinance())
    batch_sizes = []

    def fake_pipeline(candidates, fetch_timeframes, **kwargs):
        batch_sizes.append(len(candidates))
        return {
            "scan_id": "fixture-batch",
            "accounting": {
                "invalid_candidates": 0,
                "duplicate_symbols": 0,
                "selected_for_deep_analysis": len(candidates),
            },
            "results": [
                {
                    "symbol": row["symbol"],
                    "ranking_score": None,
                    "technical_analysis": {
                        "status": "hold_data_quality",
                        "directional_research_bias": "unavailable",
                        "timeframes": {},
                        "hold_reasons": ["Fixture contains no candles."],
                    },
                    "signal": "HOLD",
                    "signal_eligible": False,
                }
                for row in candidates
            ],
            "errors": [],
        }

    monkeypatch.setattr(main, "analyze_liquidity_shortlist", fake_pipeline)
    result = main._analyze_market_universe_impl(
        quote_asset="USDT",
        min_quote_volume=1_000_000,
        min_market_cap_usd=None,
        max_deep_candidates=10_000,
        universe_limit=10_000,
    )

    assert batch_sizes == [500, 1]
    assert result["pair_scan_coverage"]["eligible_pairs_discovered"] == 501
    assert result["pair_scan_coverage"]["pairs_selected_for_candles"] == 501
    assert result["pair_scan_coverage"]["pairs_attempted"] == 501
    assert result["pair_scan_coverage"]["pairs_not_scanned"] == 0
    assert result["pair_scan_coverage"]["pairs_with_complete_candles"] == 0
    assert result["pair_scan_coverage"]["status"] == "partial"
