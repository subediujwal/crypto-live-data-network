from datetime import datetime, timedelta, timezone

import pytest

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
        "scan_started_at": "2026-12-26T00:00:00+00:00",
        "asset_universe": {"source": "CoinLore", "raw_asset_row_count": 100, "discovered_asset_count": 90, "selected_asset_count": 10_000, "received_at": "2026-12-26T00:00:01+00:00"},
        "venue_snapshot": {"received_at": "2026-12-26T00:00:02+00:00", "data_status": "aggregated_screen_only"},
        "counts": {"asset_symbols_with_spot_pair": 80, "valid_trading_assets": 70, "eligible_assets": 60, "returned_candidates": 1},
        "binance_pair_universe": {
            "market_rows_received": 100,
            "valid_market_rows": 90,
            "active_spot_quote_markets": 80,
            "eligible_pairs_discovered": 70,
            "pairs_returned": 60,
            "discovery_status": "complete",
        },
        "candidates": [candidate],
        "quote_asset": "USDT",
        "thresholds": {"min_quote_volume": 1_000_000},
    }
    monkeypatch.setattr(main, "scan_binance_pair_universe", lambda **kwargs: scan)

    class FakeBinance:
        def get_server_time_ms(self, *, force_refresh=False):
            return int(datetime.now(timezone.utc).timestamp() * 1000)

        def get_klines(self, symbol, interval, limit, *, server_time_ms):
            now = datetime.now(timezone.utc)
            received = now.isoformat()
            close_time = (now - timedelta(seconds=1)).isoformat()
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
    assert [row["timeframe"] for row in observed["rows"]] == ["15m", "1h", "4h", "1d"]
    assert all(row["limit"] == 201 for row in observed["rows"])
    assert all(len(row["candles"]) == 200 for row in observed["rows"])
    assert all(all(candle["is_closed"] is True for candle in row["candles"]) for row in observed["rows"])
    assert observed["kwargs"]["max_candidates"] == 1
    assert result["decision"]["signal"] == "HOLD"
    assert result["decision"]["signal_count"] == 0
    assert result["decision"]["signal_eligible"] is False
    assert [result["coverage_contract"]["coverage"][f"{i}_{name}"]["count"] for i, name in enumerate(("discovered_market_rows","valid_market_rows","active_spot_quote_markets","eligible_pairs_discovered","pairs_included_in_scan"), start=1)] == [100,90,80,70,60]
    assert result["coverage_contract"]["coverage"]["6_complete_candles"]["count"] == 0
    assert result["coverage_contract"]["coverage"]["9_eligible_research_setups"]["count"] == 0



@pytest.mark.parametrize(("engine_signal", "expected_signal"), [("BUY", "BUY"), ("SELL", "HOLD")])
def test_universe_analyze_endpoint_requires_fresh_trade_for_conditional_decision(monkeypatch, engine_signal, expected_signal):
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
    monkeypatch.setattr(
        main,
        "scan_binance_pair_universe",
        lambda **kwargs: {"status": "screened", "scan_started_at": "2026-12-26T00:00:00+00:00", "candidates": [candidate]},
    )

    class FakeBinance:
        trade_calls = 0

        def __init__(self):
            self.server_time_calls = []
            self.klines_calls = []
            self.shared_payloads = {}

        def get_server_time_ms(self, *, force_refresh=False):
            value = int(datetime.now(timezone.utc).timestamp() * 1000) + len(self.server_time_calls)
            self.server_time_calls.append((value, force_refresh))
            return value

        def get_klines(self, symbol, interval, limit, *, server_time_ms):
            now = datetime.now(timezone.utc)
            self.klines_calls.append(interval)
            received = (now - timedelta(seconds=90)).isoformat() if self.klines_calls.count(interval) == 1 else now.isoformat()
            close_time = (now - timedelta(seconds=1)).isoformat()
            payload = self.shared_payloads.get(interval)
            if payload is None:
                payload = {
                    "exchange": "binance",
                    "symbol": symbol,
                    "timeframe": interval,
                    "source": "Binance Spot",
                    "source_url": "https://api.binance.com/api/v3/klines",
                    "received_at": received,
                    "completion_time_reference": "exchange_server_time",
                    "completion_time_timestamp": datetime.fromtimestamp(server_time_ms / 1000, timezone.utc).isoformat(),
                    "candles": [
                        {"is_closed": True, "close_time": close_time}
                        for _ in range(200)
                    ] + [{"is_closed": False, "close_time": now.isoformat()}],
                }
                self.shared_payloads[interval] = payload
            else:
                payload["received_at"] = received
                payload["completion_time_timestamp"] = datetime.fromtimestamp(server_time_ms / 1000, timezone.utc).isoformat()
            return payload

        def get_recent_trade(self, symbol, max_age_seconds=30):
            self.trade_calls += 1
            now = datetime.now(timezone.utc).isoformat()
            return {
                "exchange": "binance",
                "symbol": symbol,
                "price": "90000",
                "source_timestamp": now,
                "received_at": now,
                "data_status": "verified_recent_trade",
                "live_verified": True,
                "source": "Binance Spot",
                "source_url": "https://api.binance.com/api/v3/trades",
            }

    adapter = FakeBinance()
    monkeypatch.setattr(main, "binance_adapter", adapter)
    monkeypatch.setattr(
        main,
        "analyze_candles",
        lambda candles: {"completed_candles_only": True, "sample_size": len(candles)},
    )
    signal_reports = []

    def fake_signal(symbol, market_report, generated_at=None):
        signal_reports.append(market_report)
        assert market_report["exchange"] == "binance"
        assert market_report["fallback_used"] is False
        assert market_report["market_observation"]["live_verified"] is True
        assert len(market_report["timeframes"]) == 4
        return {
            "symbol": symbol,
            "signal": engine_signal,
            "evidence": {"bullish": {"score": 92}, "bearish": {"score": 90}},
            "is_trading_signal": False,
            "execution_enabled": False,
            "research_status": "conditional_scenario",
            "signal_direction": "bullish" if engine_signal == "BUY" else "bearish",
            "current_market": {"live_verified": True},
            "scenarios": {"bullish": {"entry_trigger": 1}} if engine_signal == "BUY" else {"bearish": {"entry_trigger": 1}},
            "data_quality": {"reasons": []},
            "signal_eligible": False,
        }

    monkeypatch.setattr(main, "build_market_signal_report", fake_signal)

    def fake_pipeline(candidates, fetch_timeframes, **kwargs):
        rows = fetch_timeframes("BTCUSDT")
        assert all(len(row["candles"]) == 200 for row in rows)
        return {
            "status": "completed",
            "finished_at": "2026-12-26T00:00:00+00:00",
            "accounting": {"signal_count": 0},
            "results": [{
                **candidate,
                "technical_analysis": {
                    "status": "ranked",
                    "directional_research_bias": "bullish",
                    "ranking_score": 90,
                    "timeframes": {
                        interval: {"status": "validated", "candle_count": 200}
                        for interval in ("15m", "1h", "4h", "1d")
                    },
                },
            }],
        }

    monkeypatch.setattr(main, "analyze_liquidity_shortlist", fake_pipeline)
    result = main.analyze_market_universe(
        quote_asset="USDT",
        min_quote_volume=1_000_000,
        min_market_cap_usd=None,
        max_deep_candidates=5,
        universe_limit=10_000,
    )

    assert adapter.trade_calls == 1
    assert len(signal_reports) == 1
    assert adapter.klines_calls == ["15m", "1h", "4h", "1d"] * 3
    assert len(adapter.server_time_calls) == 12
    # The scanner should use the adapter's short-lived server-time cache rather
    # than force one extra Binance /api/v3/time request for every timeframe.
    assert all(force_refresh is False for _, force_refresh in adapter.server_time_calls)
    assert result["deep_analysis"]["results"][0]["final_verification"]["fresh_candle_refetch"] is True
    assert result["deep_analysis"]["results"][0]["final_verification"]["fresh_candle_refetch_complete"] is True
    assert all(
        (datetime.now(timezone.utc) - datetime.fromisoformat(row["received_at"])).total_seconds() < 30
        for row in signal_reports[0]["timeframes"]
    )
    assert all(len(payload["candles"]) == 201 for payload in adapter.shared_payloads.values())
    assert result["decision"]["signal"] == expected_signal
    assert result["decision"]["execution_enabled"] is False
    assert result["decision"]["signal_eligible"] is False
    if expected_signal == "BUY":
        assert result["decision"]["symbol"] == "BTCUSDT"
        assert result["decision"]["conditional"] is True
        assert result["final_verification"]["signal_count"] == 1
        assert result["coverage_contract"]["coverage"]["8_passed_final_verification"]["count"] == 1
        assert result["coverage_contract"]["coverage"]["9_eligible_research_setups"]["count"] == 0
    else:
        assert result["decision"]["symbol"] is None
        assert result["decision"]["signal_count"] == 0
        assert "conflicts" in result["deep_analysis"]["results"][0]["final_verification"]["data_quality"]["reasons"][-1]


def test_final_verification_slots_skip_neutral_high_ranked_candidates():
    candidates = [
        {"symbol": "NEUTRAL", "technical_analysis": {"status": "ranked", "directional_research_bias": "neutral", "ranking_score": 95.0}},
        {"symbol": "R1", "technical_analysis": {"status": "ranked", "directional_research_bias": "bullish", "ranking_score": 90.0}},
        {"symbol": "R2", "technical_analysis": {"status": "ranked", "directional_research_bias": "bullish", "ranking_score": 80.0}},
        {"symbol": "R3", "technical_analysis": {"status": "ranked", "directional_research_bias": "bearish", "ranking_score": 70.0}},
    ]

    selected = main._select_ranked_directional_candidates(candidates, limit=3)

    assert [candidate["symbol"] for candidate in selected] == ["R1", "R2", "R3"]



def test_durable_analysis_reuses_saved_scan_and_completed_candidate_results(monkeypatch):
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
    saved_result = {
        **candidate,
        "technical_analysis": {
            "status": "insufficient_data",
            "directional_research_bias": "neutral",
            "hold_reasons": ["Saved candidate result from prior batch."],
        },
        "signal": "HOLD",
        "signal_eligible": False,
    }
    checkpoint = {
        "schema_version": 1,
        "current_stage": "deep_analysis",
        "scan_snapshot": {
            "status": "screened",
            "binance_pair_universe": {"eligible_pairs_discovered": 1},
            "candidates": [candidate],
            "asset_universe": {"selected_asset_count": 1},
            "venue_snapshot": {"data_status": "aggregated_screen_only"},
            "counts": {"returned_candidates": 1},
            "quote_asset": "USDT",
            "thresholds": {"min_quote_volume": 1_000_000},
        },
        "completed_results": [saved_result],
    }
    monkeypatch.setenv("APP_ACCESS_MODE", "private")
    monkeypatch.setattr(main, "BINANCE_DATA_ACCESS_ENABLED", True)
    monkeypatch.setattr(main, "UNIVERSE_SCAN_BINANCE_ENABLED", True)
    monkeypatch.setattr(
        main,
        "scan_binance_pair_universe",
        lambda **kwargs: (_ for _ in ()).throw(AssertionError("saved scan should be reused")),
    )
    observed = {}

    def fake_pipeline(candidates, fetch_timeframes, **kwargs):
        observed["completed_results"] = kwargs["completed_results"]
        return {
            "status": "completed",
            "finished_at": "2026-12-26T00:00:00+00:00",
            "accounting": {"signal_count": 0},
            "results": kwargs["completed_results"],
        }

    monkeypatch.setattr(main, "analyze_liquidity_shortlist", fake_pipeline)
    result = main._analyze_market_universe_impl(
        quote_asset="USDT",
        min_quote_volume=1_000_000,
        min_market_cap_usd=None,
        max_deep_candidates=5,
        universe_limit=10_000,
        job_checkpoint=checkpoint,
        checkpoint_callback=lambda value, progress: None,
    )

    assert observed["completed_results"] == [saved_result]
    assert result["deep_analysis"]["results"][0]["symbol"] == "BTCUSDT"
    assert result["decision"]["signal"] == "HOLD"
