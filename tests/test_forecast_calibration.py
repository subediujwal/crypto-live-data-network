from app.analysis.forecast_calibration import build_calibration_report


def _row(i, probability=0.7, outcome="up", **overrides):
    row = {
        "forecast_id": f"forecast-{i}",
        "horizon": "24h",
        "probability_up": probability,
        "actual_direction": outcome,
        "forecast_at": "2026-01-01T00:00:00Z",
        "resolved_at": "2026-01-02T00:00:00Z",
        "evaluation_status": "out_of_sample",
    }
    row.update(overrides)
    return row


def test_insufficient_history_never_claims_calibration():
    report = build_calibration_report([_row(i) for i in range(9)], "24h")
    assert report["status"] == "insufficient_history"
    assert report["calibrated"] is False
    assert report["calibrated_probability_bins"] == {}
    assert all(row["calibrated_probability_up"] is None for row in report["probability_bins"])


def test_sufficient_single_bin_reports_observed_frequency_not_forecast_score():
    rows = [_row(i, 0.7, "up" if i < 7 else "down") for i in range(20)]
    report = build_calibration_report(rows, "24h", min_samples=20, min_bucket_samples=10)
    assert report["calibrated"] is True
    assert report["sample_count"] == 20
    assert report["probability_bins"][0]["observed_up_rate"] == 0.7
    assert report["probability_bins"][0]["calibrated_probability_up"] == 0.7
    assert report["brier_score"] == 0.21


def test_flat_outcomes_are_excluded_from_binary_calibration():
    report = build_calibration_report([_row(1, outcome="flat")], "24h")
    assert report["flat_outcomes_excluded"] == 1
    assert report["sample_count"] == 0
    assert report["brier_score"] is None


def test_non_out_of_sample_future_naive_and_duplicate_records_are_rejected():
    rows = [
        _row(1, evaluation_status="in_sample"),
        _row(2, forecast_at="2026-01-01T00:00:00"),
        _row(3, resolved_at="2025-12-31T00:00:00Z"),
        _row(4, probability_up=float("nan")),
        _row(5),
        _row(5),
    ]
    report = build_calibration_report(rows, "24h")
    assert report["sample_count"] == 1
    assert report["rejected_records"] == 5


def test_probability_boundaries_are_assigned_to_valid_bins():
    rows = [_row(1, 0.0, "down"), _row(2, 1.0, "up")]
    report = build_calibration_report(rows, "24h")
    assert report["probability_bins"][0]["bucket"] == "0.0-0.1"
    assert report["probability_bins"][1]["bucket"] == "0.9-1.0"


def test_invalid_horizon_and_sample_configuration_are_rejected():
    import pytest
    with pytest.raises(ValueError):
        build_calibration_report([], "2h")
    with pytest.raises(ValueError):
        build_calibration_report([], "1h", min_samples=0)


def test_outcome_must_be_resolved_after_the_requested_horizon():
    early = _row(1, resolved_at="2026-01-01T23:59:59Z")
    report = build_calibration_report([early], "24h")
    assert report["sample_count"] == 0
    assert report["rejected_records"] == 1
