from datetime import datetime, timezone

from app import main
from app.exchanges.binance import ExchangeDataError


def test_provider_restriction_opens_circuit_breaker_for_remaining_pair_scans(monkeypatch):
    now = datetime.now(timezone.utc).isoformat()
    pairs = [
        {"symbol": "AAAUSDT", "base_asset": "AAA", "quote_asset": "USDT", "quote_volume_24h": 10_000_000},
        {"symbol": "BBBUSDT", "base_asset": "BBB", "quote_asset": "USDT", "quote_volume_24h": 9_000_000},
    ]
    scan = {
        "status": "screened",
        "scan_started_at": now,
        "quote_asset": "USDT",
        "venue_snapshot": {"received_at": now},
        "binance_pair_universe": {
            "market_rows_received": 2,
            "valid_market_rows": 2,
            "active_spot_quote_markets": 2,
            "eligible_pairs_discovered": 2,
            "pairs_returned": 2,
            "discovery_status": "complete",
            "pairs": pairs,
        },
    }
    monkeypatch.setattr(main, "scan_binance_pair_universe", lambda **kwargs: scan)

    class RestrictedBinance:
        def __init__(self):
            self.server_time_calls = 0
            self.klines_calls = 0

        def get_server_time_ms(self, *, force_refresh=False):
            self.server_time_calls += 1
            raise ExchangeDataError("HTTP 418", status_code=418, retry_after="120")

        def get_klines(self, *args, **kwargs):
            self.klines_calls += 1
            raise AssertionError("No candle request should follow the 418 restriction.")

    adapter = RestrictedBinance()
    monkeypatch.setattr(main, "binance_adapter", adapter)

    def fake_pipeline(candidates, fetch_timeframes, **kwargs):
        for row in candidates:
            fetch_timeframes(row["symbol"])
        return {
            "accounting": {"invalid_candidates": 0, "duplicate_symbols": 0},
            "results": [
                {
                    "symbol": row["symbol"],
                    "ranking_score": None,
                    "technical_analysis": {
                        "status": "hold_data_quality",
                        "directional_research_bias": "unavailable",
                        "timeframes": {},
                        "hold_reasons": ["Provider restricted the scan."],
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

    assert adapter.server_time_calls == 1
    assert adapter.klines_calls == 0
    assert result["pair_scan_coverage"]["provider_circuit_breaker"]["halted"] is True
    assert result["pair_scan_coverage"]["provider_circuit_breaker"]["upstream_status"] == 418
    assert result["pair_scan_coverage"]["status"] == "partial"
