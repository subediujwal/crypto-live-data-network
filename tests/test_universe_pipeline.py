from app.analysis import universe_pipeline


def test_analyze_liquidity_shortlist_selects_top_liquidity_and_ranks_technical(monkeypatch):
    calls = []

    def fake_analyze(symbol, timeframe_rows, **kwargs):
        calls.append(symbol)
        return {
            "symbol": symbol,
            "signal": "HOLD",
            "signal_eligible": False,
            "ranking_score": {"AAAUSDT": 71.0, "BBBUSDT": 92.0}[symbol],
            "status": "ranked",
        }

    monkeypatch.setattr(universe_pipeline, "analyze_universe_candidate", fake_analyze)

    def fetch(symbol):
        return [{"timeframe": interval} for interval in ("1h", "4h", "1d")]

    candidates = [
        {"symbol": "AAAUSDT", "quote_volume_24h": 3_000_000, "asset_id": "1"},
        {"symbol": "BBBUSDT", "quote_volume_24h": 8_000_000, "asset_id": "2"},
        {"symbol": "AAAUSDT", "quote_volume_24h": 9_000_000, "asset_id": "1-duplicate"},
        {"symbol": "CCCUSDT", "quote_volume_24h": 1_000_000, "asset_id": "3"},
        {"symbol": "BADUSDT", "quote_volume_24h": float("nan"), "asset_id": "4"},
    ]

    result = universe_pipeline.analyze_liquidity_shortlist(
        candidates, fetch, max_candidates=2, max_workers=2
    )

    assert set(calls) == {"AAAUSDT", "BBBUSDT"}
    assert [row["symbol"] for row in result["results"]] == ["BBBUSDT", "AAAUSDT"]
    assert next(row for row in result["results"] if row["symbol"] == "AAAUSDT")["asset_id"] == "1-duplicate"
    assert result["accounting"]["candidates_received"] == 5
    assert result["accounting"]["invalid_candidates"] == 1
    assert result["accounting"]["duplicate_symbols"] == 1
    assert result["accounting"]["selected_for_deep_analysis"] == 2
    assert result["accounting"]["truncated_candidates"] == 1
    assert result["accounting"]["signal_count"] == 0
    assert all(row["signal"] == "HOLD" and row["signal_eligible"] is False for row in result["results"])


def test_analyze_liquidity_shortlist_isolates_fetch_errors():
    def fetch(symbol):
        if symbol == "FAILUSDT":
            raise RuntimeError("provider unavailable")
        return []

    result = universe_pipeline.analyze_liquidity_shortlist(
        [
            {"symbol": "FAILUSDT", "quote_volume_24h": 3_000_000},
            {"symbol": "OKUSDT", "quote_volume_24h": 2_000_000},
        ],
        fetch,
        max_candidates=2,
    )

    assert result["accounting"]["deep_analyses_failed"] == 1
    assert result["accounting"]["deep_analyses_succeeded"] == 1
    assert result["errors"][0]["symbol"] == "FAILUSDT"


def test_analyze_liquidity_shortlist_rejects_unsafe_limits():
    def fetch(_symbol):
        return []

    import pytest

    with pytest.raises(ValueError):
        universe_pipeline.analyze_liquidity_shortlist([], fetch, max_candidates=501)
    with pytest.raises(ValueError):
        universe_pipeline.analyze_liquidity_shortlist([], fetch, max_workers=3)
