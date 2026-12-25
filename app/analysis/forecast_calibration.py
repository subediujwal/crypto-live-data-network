"""Out-of-sample probability calibration diagnostics for research forecasts.

This module does not generate forecasts. It measures whether previously
published probabilities correspond to observed outcomes, using only resolved
out-of-sample records. Insufficient evidence is explicitly left uncalibrated.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime
import math

HORIZON_SECONDS = {"1h": 3600, "4h": 14400, "24h": 86400, "7d": 604800}
SUPPORTED_HORIZONS = frozenset(HORIZON_SECONDS)
BUCKET_COUNT = 10


def _finite_probability(value):
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) and 0.0 <= number <= 1.0 else None


def _aware_time(value):
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        return None
    return parsed


def _outcome(value):
    if value is True or value == "up":
        return 1
    if value is False or value == "down":
        return 0
    if value == "flat":
        return None
    return "invalid"


def build_calibration_report(
    records,
    horizon,
    *,
    min_samples=30,
    min_bucket_samples=10,
):
    """Summarize resolved, out-of-sample forecasts for one horizon.

    Each accepted record must contain a unique forecast_id, matching horizon,
    probability_up in [0, 1], actual_direction ('up'/'down'/'flat'), aware
    forecast_at/resolved_at timestamps, and evaluation_status='out_of_sample'.
    Flat outcomes are excluded from binary calibration, not counted as wins.
    """
    if horizon not in SUPPORTED_HORIZONS:
        raise ValueError("Unsupported forecast horizon.")
    if isinstance(min_samples, bool) or not isinstance(min_samples, int) or min_samples < 1:
        raise ValueError("min_samples must be a positive integer.")
    if isinstance(min_bucket_samples, bool) or not isinstance(min_bucket_samples, int) or min_bucket_samples < 1:
        raise ValueError("min_bucket_samples must be a positive integer.")

    rows = records if isinstance(records, list) else []
    accepted = []
    rejected = 0
    seen = set()
    flat = 0
    for row in rows:
        if not isinstance(row, dict) or row.get("evaluation_status") != "out_of_sample":
            rejected += 1
            continue
        forecast_id = row.get("forecast_id")
        probability = _finite_probability(row.get("probability_up"))
        direction = _outcome(row.get("actual_direction"))
        forecast_time = _aware_time(row.get("forecast_at"))
        resolved_time = _aware_time(row.get("resolved_at"))
        if (
            not isinstance(forecast_id, str) or not forecast_id.strip()
            or forecast_id in seen
            or row.get("horizon") != horizon
            or probability is None
            or direction == "invalid"
            or forecast_time is None or resolved_time is None
            or (resolved_time - forecast_time).total_seconds() < HORIZON_SECONDS[horizon]
        ):
            rejected += 1
            continue
        seen.add(forecast_id)
        if direction is None:
            flat += 1
            continue
        accepted.append((probability, direction))

    bucketed = defaultdict(list)
    brier_sum = 0.0
    log_loss_sum = 0.0
    eps = 1e-12
    for probability, outcome in accepted:
        index = min(int(probability * BUCKET_COUNT), BUCKET_COUNT - 1)
        bucketed[index].append((probability, outcome))
        brier_sum += (probability - outcome) ** 2
        clipped = min(1.0 - eps, max(eps, probability))
        log_loss_sum += -(outcome * math.log(clipped) + (1 - outcome) * math.log(1 - clipped))

    count = len(accepted)
    bins = []
    calibrated_bins = {}
    weighted_gap = 0.0
    for index in range(BUCKET_COUNT):
        values = bucketed[index]
        if not values:
            continue
        n = len(values)
        mean_probability = sum(p for p, _ in values) / n
        observed_rate = sum(y for _, y in values) / n
        gap = abs(mean_probability - observed_rate)
        weighted_gap += n / count * gap if count else 0.0
        item = {
            "bucket": f"{index / 10:.1f}-{(index + 1) / 10:.1f}",
            "sample_count": n,
            "mean_forecast_probability_up": round(mean_probability, 6),
            "observed_up_rate": round(observed_rate, 6),
            "absolute_calibration_gap": round(gap, 6),
            "calibrated_probability_up": (
                round(observed_rate, 6) if count >= min_samples and n >= min_bucket_samples else None
            ),
            "calibration_status": (
                "eligible" if count >= min_samples and n >= min_bucket_samples
                else "insufficient_total_or_bucket_samples"
            ),
        }
        bins.append(item)
        if count >= min_samples and n >= min_bucket_samples:
            calibrated_bins[index] = round(observed_rate, 6)

    enough = count >= min_samples
    return {
        "schema_version": "1.0",
        "report_type": "out_of_sample_forecast_calibration",
        "horizon": horizon,
        "status": "calibration_evidence_available" if enough else "insufficient_history",
        "calibrated": enough and bool(calibrated_bins),
        "sample_count": count,
        "flat_outcomes_excluded": flat,
        "rejected_records": rejected,
        "minimum_samples_required": min_samples,
        "minimum_bucket_samples_required": min_bucket_samples,
        "brier_score": round(brier_sum / count, 6) if count else None,
        "log_loss": round(log_loss_sum / count, 6) if count else None,
        "expected_calibration_error": round(weighted_gap, 6) if count else None,
        "probability_bins": bins,
        "calibrated_probability_bins": calibrated_bins if enough else {},
        "limitations": [
            "Calibration describes historical out-of-sample forecasts, not future certainty.",
            "No probability is calibrated until the minimum resolved sample and per-bin sample requirements are met.",
            "Records must be generated without look-ahead bias and must use consistent outcome definitions.",
            "Calibration does not establish profitability, risk-adjusted returns, or suitability for trading.",
            "This module evaluates records only; it does not create forecasts or persist evaluation history.",
        ],
    }
