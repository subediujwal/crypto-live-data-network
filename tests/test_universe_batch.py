from app.analysis.universe_batch import analyze_ranked_shortlist


def test_batch_deduplicates_sorts_caps_and_accounts():
    candidates = [
        {"symbol": "ETHUSDT", "ranking_score": 80},
        {"symbol": "BTCUSDT", "ranking_score": 90},
        {"symbol": "ethusdt", "ranking_score": 99},
        {"symbol": "BAD", "ranking_score": float("nan")},
        {"symbol": "XRPUSDT", "ranking_score": 70},
        None,
    ]
    called = []

    def analyze(row):
        called.append(row["symbol"])
        return {"symbol": row["symbol"], "status": "analysed"}

    report = analyze_ranked_shortlist(candidates, analyze, max_candidates=2, max_workers=2)

    assert sorted(called) == ["BTCUSDT", "ETHUSDT"]
    assert [row["symbol"] for row in report["results"]] == ["BTCUSDT", "ETHUSDT"]
    assert report["accounting"] == {
        "candidates_received": 6,
        "invalid_candidates": 2,
        "duplicate_symbols": 1,
        "unique_ranked_candidates": 3,
        "selected_for_deep_analysis": 2,
        "truncated_candidates": 1,
        "deep_analyses_succeeded": 2,
        "deep_analyses_failed": 0,
        "signal_count": 0,
    }
    assert report["status"] == "completed"


def test_batch_isolates_callback_failures_and_identity_mismatch():
    candidates = [
        {"symbol": "AAAUSDT", "ranking_score": 90},
        {"symbol": "BBBUSDT", "ranking_score": 80},
        {"symbol": "CCCUSDT", "ranking_score": 70},
    ]

    def analyze(row):
        if row["symbol"] == "AAAUSDT":
            raise RuntimeError("provider unavailable")
        if row["symbol"] == "BBBUSDT":
            return {"symbol": "WRONGUSDT"}
        return {"symbol": "CCCUSDT", "status": "analysed"}

    report = analyze_ranked_shortlist(candidates, analyze)

    assert report["status"] == "partial"
    assert report["accounting"]["deep_analyses_succeeded"] == 1
    assert report["accounting"]["deep_analyses_failed"] == 2
    assert report["accounting"]["signal_count"] == 0
    assert [row["symbol"] for row in report["results"]] == ["CCCUSDT"]
    assert {row["symbol"] for row in report["errors"]} == {"AAAUSDT", "BBBUSDT"}


def test_batch_rejects_unbounded_configuration():
    import pytest

    with pytest.raises(ValueError):
        analyze_ranked_shortlist([], lambda row: row, max_candidates=501)
    with pytest.raises(ValueError):
        analyze_ranked_shortlist([], lambda row: row, max_workers=5)



def test_batch_resumes_completed_candidates_and_checkpoints_each_new_result():
    candidates = [
        {"symbol": "BTCUSDT", "ranking_score": 90},
        {"symbol": "ETHUSDT", "ranking_score": 80},
        {"symbol": "SOLUSDT", "ranking_score": 70},
    ]
    completed = [{"symbol": "BTCUSDT", "status": "restored"}]
    analyzed = []
    progress = []

    def analyze(row):
        analyzed.append(row["symbol"])
        return {"symbol": row["symbol"], "status": "new"}

    report = analyze_ranked_shortlist(
        candidates,
        analyze,
        max_candidates=2,
        completed_results=completed,
        progress_callback=lambda results, errors: progress.append(
            ([row["symbol"] for row in results], list(errors))
        ),
    )

    assert analyzed == ["ETHUSDT"]
    assert [row["symbol"] for row in report["results"]] == ["BTCUSDT", "ETHUSDT"]
    assert progress == [(["BTCUSDT", "ETHUSDT"], [])]
